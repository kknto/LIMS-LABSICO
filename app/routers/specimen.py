"""specimen: endpoints del dominio specimen."""

import json
import io
import os
import uuid
from datetime import date, datetime

import segno
from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from ..database import get_db
from .deps import actor, require_role
from ..services import LOCAL_TZ, approve_hash, as_enum, calculate_result, calibracion_vigente, create_audit, get_or_create_equipo, mark_ready_and_overdue, move_specimen, parse_dt, release_inventory_mold, stable_json

router = APIRouter()
LAB_STATES = {m.EspecimenEstado.recibido_curado, m.EspecimenEstado.listo_ruptura}
TERMINAL_STATES = {m.EspecimenEstado.ensayado, m.EspecimenEstado.archivado, m.EspecimenEstado.descartado, m.EspecimenEstado.anulado}

@router.post("/especimenes/{specimen_id}/recepcion")
def receive_specimen(specimen_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    specimen = db.get(m.Especimen, specimen_id)
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
    if specimen.estado not in {m.EspecimenEstado.creado_campo, m.EspecimenEstado.en_transito}:
        raise HTTPException(status_code=409, detail="El espécimen no puede recibirse desde su estado actual")
    ubicacion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == (payload.get("ubicacion_codigo") or "RECEPCION")))
    if not ubicacion:
        raise HTTPException(status_code=422, detail="Ubicacion no encontrada")
    move_specimen(db, specimen, ubicacion, m.EspecimenEstado.recibido_curado, user, payload.get("observaciones"))
    db.commit()
    return {"id": specimen.id, "estado": specimen.estado.value, "ubicacion_codigo": ubicacion.codigo}

@router.post("/especimenes/{specimen_id}/liberar-molde")
def release_specimen_mold(specimen_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    specimen = db.scalar(select(m.Especimen).options(selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item)).where(m.Especimen.id == specimen_id))
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
    next_state = as_enum(m.InventarioEstado, payload.get("estado"), m.InventarioEstado.disponible)
    item = release_inventory_mold(db, specimen, user.id, next_state, payload.get("reason") or payload.get("motivo"))
    db.commit()
    db.refresh(item)
    return {"especimen_id": specimen.id, "inventario_item_id": item.id, "codigo": item.codigo, "estado": item.estado.value}

@router.post("/especimenes/{specimen_id}/movimientos")
def specimen_move(specimen_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    specimen = db.get(m.Especimen, specimen_id)
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
    ubicacion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == payload.get("ubicacion_codigo")))
    if not ubicacion:
        raise HTTPException(status_code=422, detail="Ubicacion no encontrada")
    estado = as_enum(m.EspecimenEstado, payload.get("estado"), specimen.estado)
    allowed = {
        m.EspecimenEstado.recibido_curado: {m.EspecimenEstado.recibido_curado, m.EspecimenEstado.listo_ruptura},
        m.EspecimenEstado.listo_ruptura: {m.EspecimenEstado.listo_ruptura},
    }
    if estado not in allowed.get(specimen.estado, set()):
        raise HTTPException(status_code=409, detail="Transición de estado no permitida")
    move_specimen(db, specimen, ubicacion, estado, user, payload.get("observaciones"))
    db.commit()
    return {"id": specimen.id, "estado": specimen.estado.value, "ubicacion_codigo": ubicacion.codigo}

@router.post("/jobs/mark-ready")
def mark_ready(db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    result = mark_ready_and_overdue(db)
    db.commit()
    return result

@router.post("/especimenes/{specimen_id}/ensaye")
def test_specimen(specimen_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    specimen = db.scalar(select(m.Especimen).options(selectinload(m.Especimen.tipo_molde)).where(m.Especimen.id == specimen_id))
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
    if specimen.muestra.estado == m.MuestraEstado.anulada or specimen.estado not in LAB_STATES:
        raise HTTPException(status_code=409, detail="El espécimen debe estar recibido y activo para ensayarse")
    if specimen.resultado:
        raise HTTPException(status_code=409, detail="El espécimen ya tiene un resultado; use rectificación")
    equipment_code = (payload.get("equipo") or {}).get("codigo") or payload.get("equipo_codigo") or "PRENSA-01"
    equipo = db.scalar(select(m.EquipoLaboratorio).where(m.EquipoLaboratorio.codigo == equipment_code, m.EquipoLaboratorio.is_active.is_(True)))
    if not equipo or equipo.tipo != m.EquipoTipo.prensa_compresion:
        raise HTTPException(status_code=422, detail="Seleccione una prensa activa del catálogo autorizado")
    fecha_ensaye = parse_dt(payload.get("fecha_ensaye")) or datetime.now(LOCAL_TZ)
    if not calibracion_vigente(equipo, fecha_ensaye):
        db.add(m.Alerta(tipo=m.AlertaTipo.calibracion_vencida, severidad=m.AlertaSeveridad.critica, muestra_id=specimen.muestra_id, especimen_id=specimen.id, mensaje="Equipo de ensaye con calibracion vencida.", datos_json=stable_json({"equipo": equipo.codigo})))
        db.commit()
        raise HTTPException(status_code=409, detail="Equipo con calibracion vencida")
    calculated = calculate_result(specimen, payload)
    result = m.ResultadoEnsaye(
        especimen_id=specimen.id,
        tipo_ensaye=calculated["tipo_ensaye"],
        fecha_ensaye=calculated["fecha_ensaye"],
        operador_id=user.id,
        equipo_prensa_id=equipo.id,
        masa_kg=calculated["masa_kg"],
        carga_maxima_kgf=calculated["carga_maxima_kgf"],
        resistencia_kg_cm2=calculated["resistencia_kg_cm2"],
        modulo_ruptura_kg_cm2=calculated["modulo_ruptura_kg_cm2"],
        tipo_falla=payload.get("tipo_falla"),
        edad_real_dias=calculated["edad_real_dias"],
        observaciones=payload.get("observaciones"),
        area_cm2=calculated["area_cm2"],
        diametro_cm=specimen.tipo_molde.diametro_cm,
        geometria_origen="tipo_molde",
        calibracion_snapshot_json=stable_json({"equipo": equipo.codigo, "fecha_calibracion": str(equipo.fecha_calibracion), "fecha_vencimiento": str(equipo.fecha_vencimiento_calibracion)}),
    )
    db.add(result)
    specimen.estado = m.EspecimenEstado.ensayado
    db.flush()
    create_audit(db, user.id, "resultados_ensaye", result.id, "capturar", after={"especimen_id": specimen.id})
    db.commit()
    db.refresh(result)
    return {"id": result.id, "revision": result.revision, "estado": result.estado.value, "resistencia_kg_cm2": float(result.resistencia_kg_cm2) if result.resistencia_kg_cm2 else None, "edad_real_dias": float(result.edad_real_dias) if result.edad_real_dias else None}

@router.patch("/resultados/{result_id}")
def patch_result(result_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    result = db.get(m.ResultadoEnsaye, result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Resultado no encontrado")
    if result.estado == m.ResultadoEstado.aprobado:
        raise HTTPException(status_code=409, detail="Resultado aprobado es inmutable; use rectificacion")
    before = {"observaciones": result.observaciones}
    result.observaciones = payload.get("observaciones", result.observaciones)
    create_audit(db, user.id, "resultados_ensaye", result.id, "editar", before=before, after={"observaciones": result.observaciones})
    db.commit()
    return {"id": result.id, "estado": result.estado.value}

@router.post("/resultados/{result_id}/aprobar")
def approve_result(result_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    result = db.get(m.ResultadoEnsaye, result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Resultado no encontrado")
    if result.estado == m.ResultadoEstado.aprobado:
        raise HTTPException(status_code=409, detail="Resultado ya aprobado")
    result.estado = m.ResultadoEstado.aprobado
    result.firmado_por_id = user.id
    result.firmado_at = datetime.now(LOCAL_TZ)
    result.hash_resultado = approve_hash(result)
    create_audit(db, user.id, "resultados_ensaye", result.id, "aprobar", after={"hash_resultado": result.hash_resultado})
    db.commit()
    return {"id": result.id, "estado": result.estado.value, "hash_resultado": result.hash_resultado}

@router.post("/resultados/{result_id}/rectificar")
def rectify_result(result_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    result = db.get(m.ResultadoEnsaye, result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Resultado no encontrado")
    if not payload.get("reason"):
        raise HTTPException(status_code=422, detail="La rectificacion requiere reason")
    if not result.es_actual:
        raise HTTPException(status_code=409, detail="Solo puede rectificarse la revisión actual")
    before = {"estado": result.estado.value, "hash_resultado": result.hash_resultado, "revision": result.revision}
    specimen = db.scalar(select(m.Especimen).options(selectinload(m.Especimen.tipo_molde)).where(m.Especimen.id == result.especimen_id))
    values = {
        "tipo_ensaye": "compresion",
        "fecha_ensaye": payload.get("fecha_ensaye") or parse_dt(result.fecha_ensaye).isoformat(),
        "masa_kg": payload.get("masa_kg", result.masa_kg),
        "carga_maxima_kgf": payload.get("carga_maxima_kgf", result.carga_maxima_kgf),
    }
    calculated = calculate_result(specimen, values)
    replacement = m.ResultadoEnsaye(
        especimen_id=result.especimen_id, revision=result.revision + 1, sustituye_a_id=result.id,
        motivo_revision=payload["reason"], tipo_ensaye=m.TipoEnsaye.compresion,
        fecha_ensaye=calculated["fecha_ensaye"], operador_id=user.id, equipo_prensa_id=result.equipo_prensa_id,
        masa_kg=calculated["masa_kg"], carga_maxima_kgf=calculated["carga_maxima_kgf"],
        resistencia_kg_cm2=calculated["resistencia_kg_cm2"], edad_real_dias=calculated["edad_real_dias"],
        tipo_falla=payload.get("tipo_falla", result.tipo_falla), observaciones=payload.get("observaciones", result.observaciones),
        area_cm2=calculated["area_cm2"], diametro_cm=result.diametro_cm, geometria_origen=result.geometria_origen,
        calibracion_snapshot_json=result.calibracion_snapshot_json,
    )
    result.es_actual = False
    result.estado = m.ResultadoEstado.rectificado
    db.add(replacement)
    db.flush()
    versions = db.scalars(select(m.InformeVersion).join(m.Informe).where(m.Informe.muestra_id == specimen.muestra_id, m.InformeVersion.estado == "vigente")).all()
    for version in versions:
        version.estado = "pendiente_rectificacion"
    create_audit(db, user.id, "resultados_ensaye", replacement.id, "rectificar", before=before, after={"estado": replacement.estado.value, "revision": replacement.revision}, reason=payload.get("reason"))
    db.commit()
    return {"id": replacement.id, "sustituye_a_id": result.id, "revision": replacement.revision, "estado": replacement.estado.value}


@router.post("/especimenes/{specimen_id}/descartar")
def discard_specimen(specimen_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    reason = (payload or {}).get("reason")
    if not reason:
        raise HTTPException(status_code=422, detail="El descarte requiere motivo")
    specimen = db.get(m.Especimen, specimen_id)
    if not specimen or specimen.estado in TERMINAL_STATES:
        raise HTTPException(status_code=409, detail="El espécimen no puede descartarse")
    before = {"estado": specimen.estado.value}
    specimen.estado = m.EspecimenEstado.descartado
    specimen.observaciones = reason
    create_audit(db, user.id, "especimenes", specimen.id, "descartar", before=before, after={"estado": specimen.estado.value}, reason=reason)
    db.commit()
    return {"id": specimen.id, "estado": specimen.estado.value, "reason": reason}

@router.get("/alertas")
def list_alerts(db: Session = Depends(get_db)):
    return [
        {
            "id": x.id,
            "tipo": x.tipo.value,
            "severidad": x.severidad.value,
            "estado": x.estado.value,
            "mensaje": x.mensaje,
            "muestra_id": x.muestra_id,
            "especimen_id": x.especimen_id,
            "created_at": parse_dt(x.created_at).isoformat() if x.created_at else None,
            "acknowledged_at": parse_dt(x.acknowledged_at).isoformat() if x.acknowledged_at else None,
            "resolved_at": parse_dt(x.resolved_at).isoformat() if x.resolved_at else None,
        }
        for x in db.scalars(select(m.Alerta).order_by(m.Alerta.created_at.desc())).all()
    ]

@router.post("/alertas/{alert_id}/ack")
def acknowledge_alert(alert_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    alerta = db.get(m.Alerta, alert_id)
    if not alerta:
        raise HTTPException(status_code=404, detail="Alerta no encontrada")
    before = {"estado": alerta.estado.value}
    alerta.estado = m.AlertaEstado.reconocida
    alerta.acknowledged_by_id = user.id
    alerta.acknowledged_at = datetime.now(LOCAL_TZ)
    create_audit(db, user.id, "alertas", alerta.id, "reconocer", before=before, after={"estado": alerta.estado.value})
    db.commit()
    return {"id": alerta.id, "estado": alerta.estado.value}

@router.post("/alertas/{alert_id}/resolver")
def resolve_alert(alert_id: str, payload: dict | None = None, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    alerta = db.get(m.Alerta, alert_id)
    if not alerta:
        raise HTTPException(status_code=404, detail="Alerta no encontrada")
    before = {"estado": alerta.estado.value}
    alerta.estado = m.AlertaEstado.resuelta
    alerta.resolved_by_id = user.id
    alerta.resolved_at = datetime.now(LOCAL_TZ)
    create_audit(db, user.id, "alertas", alerta.id, "resolver", before=before, after={"estado": alerta.estado.value}, reason=(payload or {}).get("reason"))
    db.commit()
    return {"id": alerta.id, "estado": alerta.estado.value}
