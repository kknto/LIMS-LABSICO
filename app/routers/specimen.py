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

@router.post("/especimenes/{specimen_id}/recepcion")
def receive_specimen(specimen_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    specimen = db.get(m.Especimen, specimen_id)
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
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
    if specimen.resultado and specimen.resultado.estado == m.ResultadoEstado.aprobado:
        raise HTTPException(status_code=409, detail="Resultado aprobado es inmutable")
    equipo = get_or_create_equipo(db, payload.get("equipo") or {"codigo": "PRENSA-01", "tipo": "prensa_compresion", "descripcion": "Prensa"})
    fecha_ensaye = parse_dt(payload.get("fecha_ensaye")) or datetime.now(LOCAL_TZ)
    if not calibracion_vigente(equipo, fecha_ensaye) and not payload.get("autorizar_calibracion_vencida"):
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
    )
    db.add(result)
    specimen.estado = m.EspecimenEstado.ensayado
    db.flush()
    create_audit(db, user.id, "resultados_ensaye", result.id, "capturar", after={"especimen_id": specimen.id})
    db.commit()
    db.refresh(result)
    return {"id": result.id, "estado": result.estado.value, "resistencia_kg_cm2": float(result.resistencia_kg_cm2) if result.resistencia_kg_cm2 else None, "edad_real_dias": float(result.edad_real_dias) if result.edad_real_dias else None}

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
    before = {"estado": result.estado.value, "hash_resultado": result.hash_resultado}
    result.estado = m.ResultadoEstado.rectificado
    create_audit(db, user.id, "resultados_ensaye", result.id, "rectificar", before=before, after={"estado": result.estado.value}, reason=payload.get("reason"))
    db.commit()
    return {"id": result.id, "estado": result.estado.value}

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
