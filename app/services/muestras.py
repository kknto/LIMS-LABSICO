"""muestras: funciones de muestras."""

import hashlib
import csv
import io
import json
import math
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import unicodedata
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from .base import LOCAL_TZ, as_enum, create_audit, decimal_or_none, new_qr_token, next_folio, parse_dt, sha256_data, stable_json
from .equipos import calibracion_vigente, get_or_create_equipo
from .catalogos import get_or_create_cliente, get_or_create_concretera, get_or_create_obra, get_or_create_personal, get_or_create_remision, next_codigo_muestra, verify_url
from .inventario import assign_inventory_mold, create_inventory_movement, get_inventory_item_by_code, get_tipo_molde, validate_inventory_for_specimens

def calcular_programacion(db: Session, fecha_muestreo: datetime, edad_dias: int, tipo_ensaye: m.TipoEnsaye = m.TipoEnsaye.compresion) -> dict:
    base_local = fecha_muestreo.astimezone(LOCAL_TZ) if fecha_muestreo.tzinfo else fecha_muestreo.replace(tzinfo=LOCAL_TZ)
    objetivo = base_local + timedelta(days=edad_dias)
    regla = db.scalar(
        select(m.ReglaEdadEnsaye).where(
            m.ReglaEdadEnsaye.tipo_ensaye == tipo_ensaye,
            m.ReglaEdadEnsaye.edad_dias == edad_dias,
            m.ReglaEdadEnsaye.is_active.is_(True),
        )
    )
    antes = timedelta(minutes=regla.tolerancia_antes_min if regla else 0)
    despues = timedelta(minutes=regla.tolerancia_despues_min if regla else 0)
    return {
        "fecha_ruptura_programada": objetivo,
        "fecha_ruptura_limite": objetivo + despues,
        "ventana_inicio": objetivo - antes,
        "ventana_fin": objetivo + despues,
    }

def add_alert(db: Session, tipo: m.AlertaTipo, severidad: m.AlertaSeveridad, mensaje: str, muestra_id=None, especimen_id=None, datos=None):
    exists = db.scalar(
        select(m.Alerta).where(
            m.Alerta.tipo == tipo,
            m.Alerta.estado == m.AlertaEstado.abierta,
            m.Alerta.muestra_id == muestra_id,
            m.Alerta.especimen_id == especimen_id,
        )
    )
    if exists:
        return exists
    alerta = m.Alerta(
        tipo=tipo,
        severidad=severidad,
        mensaje=mensaje,
        muestra_id=muestra_id,
        especimen_id=especimen_id,
        datos_json=stable_json(datos or {}),
    )
    db.add(alerta)
    return alerta

def evaluate_sample_alerts(db: Session, muestra: m.MuestraCampo):
    mezcla = muestra.mezcla
    if mezcla and mezcla.revenimiento_nominal_cm is not None and mezcla.revenimiento_obtenido_cm is not None and mezcla.revenimiento_tolerancia_cm is not None:
        diff = abs(float(mezcla.revenimiento_obtenido_cm) - float(mezcla.revenimiento_nominal_cm))
        if diff > float(mezcla.revenimiento_tolerancia_cm):
            add_alert(
                db,
                m.AlertaTipo.revenimiento_fuera_tolerancia,
                m.AlertaSeveridad.alta,
                "Revenimiento obtenido fuera de tolerancia configurada.",
                muestra_id=muestra.id,
                datos={"diferencia_cm": diff},
            )
    tiempos = muestra.tiempos
    if tiempos and tiempos.salida_planta and tiempos.fin_descarga:
        total = parse_dt(tiempos.fin_descarga) - parse_dt(tiempos.salida_planta)
        if total > timedelta(minutes=120):
            add_alert(
                db,
                m.AlertaTipo.descarga_prolongada,
                m.AlertaSeveridad.media,
                "Tiempo total de traslado/descarga mayor a 120 minutos.",
                muestra_id=muestra.id,
                datos={"minutos": total.total_seconds() / 60},
            )

def mark_ready_and_overdue(db: Session, now: datetime | None = None):
    now = now or datetime.now(LOCAL_TZ)
    ready = db.scalars(
        select(m.Especimen).where(
            m.Especimen.estado == m.EspecimenEstado.recibido_curado,
            m.Especimen.fecha_ruptura_programada <= now,
        )
    ).all()
    for especimen in ready:
        especimen.estado = m.EspecimenEstado.listo_ruptura
    overdue = db.scalars(
        select(m.Especimen).where(
            m.Especimen.estado.in_([m.EspecimenEstado.recibido_curado, m.EspecimenEstado.listo_ruptura]),
            m.Especimen.fecha_ruptura_limite.is_not(None),
            m.Especimen.fecha_ruptura_limite < now,
        )
    ).all()
    for especimen in overdue:
        add_alert(
            db,
            m.AlertaTipo.especimen_vencido,
            m.AlertaSeveridad.alta,
            "Especimen vencido sin ensayar.",
            muestra_id=especimen.muestra_id,
            especimen_id=especimen.id,
        )
    return {"ready": len(ready), "overdue": len(overdue)}

def _active_or_latest_assignment(specimen: m.Especimen) -> m.InventarioItem | None:
    latest = None
    for assignment in specimen.asignaciones_molde:
        if assignment.released_at is None:
            return assignment.inventario_item
        if latest is None or parse_dt(assignment.assigned_at) > parse_dt(latest.assigned_at):
            latest = assignment
    return latest.inventario_item if latest else None

def serialize_daily_break_specimen(specimen: m.Especimen, group: str, public_base_url: str = "http://127.0.0.1:8001") -> dict:
    muestra = specimen.muestra
    remision = muestra.remision
    molde = _active_or_latest_assignment(specimen)
    fecha_programada = parse_dt(specimen.fecha_ruptura_programada)
    fecha_limite = parse_dt(specimen.fecha_ruptura_limite)
    return {
        "id": specimen.id,
        "grupo": group,
        "codigo_especimen": specimen.codigo_especimen or specimen.codigo_fisico,
        "codigo_fisico": specimen.codigo_fisico,
        "qr_token": specimen.qr_token,
        "verify_url": verify_url("especimen", specimen.qr_token, public_base_url) if specimen.qr_token else None,
        "numero_consecutivo": specimen.numero_consecutivo,
        "estado": specimen.estado.value,
        "edad_programada_dias": specimen.edad_programada_dias,
        "tipo_molde_codigo": specimen.tipo_molde.codigo if specimen.tipo_molde else None,
        "fecha_ruptura_programada": fecha_programada.isoformat() if fecha_programada else None,
        "fecha_ruptura_limite": fecha_limite.isoformat() if fecha_limite else None,
        "molde_fisico_codigo": molde.codigo if molde else None,
        "ubicacion_codigo": specimen.ubicacion_actual.codigo if specimen.ubicacion_actual else None,
        "ubicacion_descripcion": specimen.ubicacion_actual.descripcion if specimen.ubicacion_actual else None,
        "observaciones": specimen.observaciones,
        "muestra": {
            "id": muestra.id,
            "folio": muestra.folio,
            "codigo_muestra": muestra.codigo_muestra,
            "estado": muestra.estado.value,
            "elemento": muestra.elemento,
            "fecha_muestreo": parse_dt(muestra.fecha_muestreo).isoformat(),
        },
        "remision": {
            "id": remision.id if remision else None,
            "folio_interno": remision.folio_interno if remision else None,
            "numero_remision": remision.numero_remision if remision else (muestra.mezcla.remision if muestra.mezcla else None),
        },
        "cliente": {
            "id": muestra.cliente_id,
            "razon_social": muestra.cliente.razon_social,
        },
        "obra": {
            "id": muestra.obra_id,
            "nombre": muestra.obra.nombre,
        },
        "resultado": {
            "id": specimen.resultado.id,
            "estado": specimen.resultado.estado.value,
            "fecha_ensaye": parse_dt(specimen.resultado.fecha_ensaye).isoformat(),
        }
        if specimen.resultado
        else None,
    }

def specimen_lifecycle(estado: m.EspecimenEstado | str | None) -> list[dict]:
    current = estado.value if hasattr(estado, "value") else str(estado or "")
    steps = [
        ("creado_campo", "Campo"),
        ("en_transito", "Transito"),
        ("recibido_curado", "Curado"),
        ("listo_ruptura", "Listo"),
        ("ensayado", "Ensayado"),
        ("archivado", "Archivado"),
    ]
    order = [step[0] for step in steps]
    current_index = order.index(current) if current in order else -1
    return [
        {
            "estado": value,
            "label": label,
            "status": "done" if index < current_index else "current" if index == current_index else "pending",
        }
        for index, (value, label) in enumerate(steps)
    ]

def _latest_specimen_movements(db: Session, specimen_ids: list[str]) -> dict[str, list[dict]]:
    if not specimen_ids:
        return {}
    locations = {row.id: row.codigo for row in db.scalars(select(m.UbicacionLaboratorio)).all()}
    rows = db.scalars(
        select(m.MovimientoEspecimen)
        .where(m.MovimientoEspecimen.especimen_id.in_(specimen_ids))
        .order_by(m.MovimientoEspecimen.moved_at.desc())
    ).all()
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row.especimen_id, []).append(
            {
                "id": row.id,
                "estado_anterior": row.estado_anterior.value if row.estado_anterior else None,
                "estado_nuevo": row.estado_nuevo.value,
                "ubicacion_origen": locations.get(row.ubicacion_origen_id),
                "ubicacion_destino": locations.get(row.ubicacion_destino_id),
                "moved_at": parse_dt(row.moved_at).isoformat() if row.moved_at else None,
                "observaciones": row.observaciones,
            }
        )
    return grouped

def serialize_sample(muestra: m.MuestraCampo, public_base_url: str = "http://127.0.0.1:8001") -> dict:
    active_by_specimen = {}
    for specimen in muestra.especimenes:
        for assignment in specimen.asignaciones_molde:
            if assignment.released_at is None:
                active_by_specimen[specimen.id] = assignment.inventario_item
                break
    return {
        "id": muestra.id,
        "folio": muestra.folio,
        "codigo_muestra": muestra.codigo_muestra,
        "qr_token": muestra.qr_token,
        "verify_url": verify_url("muestra", muestra.qr_token, public_base_url) if muestra.qr_token else None,
        "remision_id": muestra.remision_id,
        "remision_folio": muestra.remision.folio_interno if muestra.remision else None,
        "numero_remision": muestra.remision.numero_remision if muestra.remision else (muestra.mezcla.remision if muestra.mezcla else None),
        "estado": muestra.estado.value,
        "cliente": muestra.cliente.razon_social,
        "obra": muestra.obra.nombre,
        "laboratorista": muestra.laboratorista_campo.nombre if muestra.laboratorista_campo else None,
        "laboratorista_id": muestra.laboratorista_campo_id,
        "residente": muestra.residente_obra.nombre if muestra.residente_obra else None,
        "elemento": muestra.elemento,
        "fecha_muestreo": parse_dt(muestra.fecha_muestreo).isoformat(),
        "sync_version": muestra.sync_version,
        "especimenes": [
            {
                "id": e.id,
                "codigo_fisico": e.codigo_fisico,
                "codigo_especimen": e.codigo_especimen,
                "qr_token": e.qr_token,
                "verify_url": verify_url("especimen", e.qr_token, public_base_url) if e.qr_token else None,
                "numero_consecutivo": e.numero_consecutivo,
                "estado": e.estado.value,
                "tipo_molde_codigo": e.tipo_molde.codigo if e.tipo_molde else None,
                "molde_fisico_codigo": active_by_specimen[e.id].codigo if e.id in active_by_specimen else None,
                "edad_programada_dias": e.edad_programada_dias,
                "fecha_ruptura_programada": parse_dt(e.fecha_ruptura_programada).isoformat(),
                "fecha_ruptura_limite": parse_dt(e.fecha_ruptura_limite).isoformat() if e.fecha_ruptura_limite else None,
            }
            for e in muestra.especimenes
        ],
    }

def create_sample_from_payload(db: Session, data: dict, device_id: str | None = None, actor_id: str | None = None) -> m.MuestraCampo:
    local_id = data.get("local_id") or data.get("client_local_id")
    if device_id and local_id:
        existing = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.origen_dispositivo_id == device_id, m.MuestraCampo.client_local_id == local_id))
        if existing:
            return existing

    specimens = data.get("especimenes") or [{"tipo_molde_codigo": "E-15x30", "edad_programada_dias": d} for d in (7, 14, 28, 28)]
    if len(specimens) != 4 and not data.get("observaciones"):
        raise HTTPException(status_code=422, detail="Una muestra debe tener 4 especimenes, salvo motivo registrado en observaciones")
    inventory_conflicts = validate_inventory_for_specimens(db, specimens)
    if inventory_conflicts:
        raise HTTPException(status_code=409, detail={"error": "conflicto_inventario", "conflicts": inventory_conflicts})

    cliente = get_or_create_cliente(db, data.get("cliente") or {}, device_id)
    obra = get_or_create_obra(db, cliente, data.get("obra") or {}, device_id)
    residente = get_or_create_personal(db, data.get("residente"), m.PersonalRol.residente_obra, device_id) if data.get("residente") else None
    laboratorista = get_or_create_personal(db, data.get("laboratorista") or {}, m.PersonalRol.laboratorista_campo, device_id)
    fecha_muestreo = parse_dt(data.get("fecha_muestreo")) or datetime.now(LOCAL_TZ)
    mezcla_data = data.get("mezcla") or {}
    remision_payload = data.get("remision") or {
        "id": data.get("remision_id"),
        "local_id": data.get("remision_local_id"),
        "numero_remision": mezcla_data.get("remision"),
        "camion": mezcla_data.get("camion"),
        "volumen_m3": mezcla_data.get("volumen_m3"),
        "concretera": mezcla_data.get("concretera"),
        "fecha_colado": data.get("fecha_muestreo"),
    }
    remision = get_or_create_remision(db, remision_payload, cliente, obra, mezcla_data, fecha_muestreo, device_id)
    codigo_muestra = data.get("codigo_muestra") or next_codigo_muestra(db, remision)

    muestra = m.MuestraCampo(
        folio=next_folio(db, "M", m.MuestraCampo),
        remision_id=remision.id,
        codigo_muestra=codigo_muestra,
        qr_token=data.get("qr_token") or new_qr_token(),
        cliente_id=cliente.id,
        obra_id=obra.id,
        fecha_muestreo=fecha_muestreo,
        localizacion=data.get("localizacion") or obra.localizacion,
        procedencia=data.get("procedencia") or obra.procedencia_default,
        elemento=data.get("elemento") or "Elemento no especificado",
        residente_obra_id=residente.id if residente else None,
        laboratorista_campo_id=laboratorista.id,
        observaciones=data.get("observaciones"),
        estado=as_enum(m.MuestraEstado, data.get("estado"), m.MuestraEstado.cerrada_en_campo),
        origen_dispositivo_id=device_id or data.get("origen_dispositivo_id"),
        client_local_id=local_id,
        client_created_at=parse_dt(data.get("client_created_at")),
        client_updated_at=parse_dt(data.get("client_updated_at")),
        closed_at=parse_dt(data.get("closed_at")) or datetime.now(LOCAL_TZ),
    )
    db.add(muestra)
    db.flush()

    tiempos = data.get("tiempos") or {}
    muestra.tiempos = m.TiemposLogistica(
        muestra_id=muestra.id,
        salida_planta=parse_dt(tiempos.get("salida_planta")),
        llegada_obra=parse_dt(tiempos.get("llegada_obra")),
        inicio_descarga=parse_dt(tiempos.get("inicio_descarga")),
        fin_descarga=parse_dt(tiempos.get("fin_descarga")),
    )

    concretera = get_or_create_concretera(db, mezcla_data.get("concretera"))
    muestra.mezcla = m.EspecificacionMezcla(
        muestra_id=muestra.id,
        concretera_id=concretera.id if concretera else None,
        remision=remision.numero_remision or mezcla_data.get("remision"),
        camion=mezcla_data.get("camion"),
        volumen_m3=decimal_or_none(mezcla_data.get("volumen_m3")),
        cemento=mezcla_data.get("cemento"),
        tipo_concreto=mezcla_data.get("tipo_concreto"),
        resistencia_diseno_kg_cm2=decimal_or_none(mezcla_data.get("resistencia_diseno_kg_cm2") or 250),
        tma_mm=decimal_or_none(mezcla_data.get("tma_mm")),
        revenimiento_nominal_cm=decimal_or_none(mezcla_data.get("revenimiento_nominal_cm")),
        revenimiento_tolerancia_cm=decimal_or_none(mezcla_data.get("revenimiento_tolerancia_cm")),
        revenimiento_obtenido_cm=decimal_or_none(mezcla_data.get("revenimiento_obtenido_cm")),
        contenido_aire_pct=decimal_or_none(mezcla_data.get("contenido_aire_pct")),
        temperatura_ambiente_c=decimal_or_none(mezcla_data.get("temperatura_ambiente_c")),
        temperatura_concreto_c=decimal_or_none(mezcla_data.get("temperatura_concreto_c")),
    )

    for idx, specimen_data in enumerate(specimens, start=1):
        molde = get_tipo_molde(db, specimen_data.get("tipo_molde_codigo") or "E-15x30")
        edad = int(specimen_data.get("edad_programada_dias") or 28)
        programacion = calcular_programacion(db, fecha_muestreo, edad, m.TipoEnsaye.compresion)
        codigo_especimen = specimen_data.get("codigo_especimen") or f"{codigo_muestra}-C{idx:02d}"
        specimen = m.Especimen(
            muestra_id=muestra.id,
            tipo_molde_id=molde.id,
            numero_consecutivo=int(specimen_data.get("numero_consecutivo") or idx),
            codigo_fisico=specimen_data.get("codigo_fisico") or codigo_especimen,
            codigo_especimen=codigo_especimen,
            qr_token=specimen_data.get("qr_token") or new_qr_token(),
            edad_programada_dias=edad,
            fecha_muestreo_base=fecha_muestreo,
            fecha_ruptura_programada=programacion["fecha_ruptura_programada"],
            fecha_ruptura_limite=programacion["fecha_ruptura_limite"],
            estado=m.EspecimenEstado.creado_campo,
            observaciones=specimen_data.get("observaciones"),
        )
        db.add(specimen)
        db.flush()
        if specimen_data.get("inventario_item_codigo"):
            item = get_inventory_item_by_code(db, specimen_data["inventario_item_codigo"])
            assign_inventory_mold(db, item, specimen, muestra, actor_id)

    for equipo_data in data.get("equipos_usados") or []:
        equipo = get_or_create_equipo(db, equipo_data)
        db.add(
            m.MuestraEquipoUso(
                muestra_id=muestra.id,
                equipo_id=equipo.id,
                uso=equipo_data.get("uso") or equipo.tipo.value,
                calibracion_vigente=calibracion_vigente(equipo, fecha_muestreo),
                observaciones=equipo_data.get("observaciones"),
            )
        )

    for evidencia in data.get("evidencias") or []:
        db.add(
            m.EvidenciaDigital(
                muestra_id=muestra.id,
                client_local_id=evidencia.get("client_local_id") or evidencia.get("local_id"),
                tipo=as_enum(m.EvidenciaTipo, evidencia.get("tipo"), m.EvidenciaTipo.otro),
                storage_key=evidencia.get("storage_key") or f"offline/{local_id}/{uuid.uuid4()}",
                mime_type=evidencia.get("mime_type") or "application/octet-stream",
                sha256=evidencia.get("sha256") or sha256_data(evidencia),
                captured_by_id=laboratorista.id,
                captured_at=parse_dt(evidencia.get("captured_at")) or datetime.now(LOCAL_TZ),
                metadata_json=stable_json(evidencia.get("metadata") or {}),
            )
        )

    evaluate_sample_alerts(db, muestra)
    create_audit(db, actor_id, "muestras_campo", muestra.id, "crear_cerrar_campo", after={"folio": muestra.folio})
    db.flush()
    return muestra

def move_specimen(db: Session, specimen: m.Especimen, ubicacion: m.UbicacionLaboratorio, estado: m.EspecimenEstado, responsable: m.Personal, observaciones: str | None = None):
    before = {"estado": specimen.estado.value, "ubicacion_actual_id": specimen.ubicacion_actual_id}
    db.add(
        m.MovimientoEspecimen(
            especimen_id=specimen.id,
            ubicacion_origen_id=specimen.ubicacion_actual_id,
            ubicacion_destino_id=ubicacion.id,
            estado_anterior=specimen.estado,
            estado_nuevo=estado,
            responsable_id=responsable.id,
            observaciones=observaciones,
        )
    )
    specimen.ubicacion_actual_id = ubicacion.id
    specimen.estado = estado
    if estado == m.EspecimenEstado.recibido_curado:
        for assignment in specimen.asignaciones_molde:
            if assignment.released_at is None:
                create_inventory_movement(
                    db,
                    assignment.inventario_item,
                    m.InventarioEstado.en_curado,
                    responsable.id,
                    f"Recepcion de especimen {specimen.codigo_fisico}",
                    ubicacion.id,
                )
    create_audit(db, responsable.id, "especimenes", specimen.id, "movimiento", before=before, after={"estado": estado.value, "ubicacion_actual_id": ubicacion.id})

def calculate_result(specimen: m.Especimen, data: dict) -> dict:
    tipo = as_enum(m.TipoEnsaye, data.get("tipo_ensaye"), m.TipoEnsaye.compresion)
    if tipo != m.TipoEnsaye.compresion:
        raise HTTPException(status_code=422, detail="El piloto solo admite ensayes de compresión")
    carga = decimal_or_none(data.get("carga_maxima_kgf"))
    masa = decimal_or_none(data.get("masa_kg"))
    if carga is None or carga <= 0:
        raise HTTPException(status_code=422, detail="La carga máxima debe ser mayor que cero y expresarse en kgf")
    if masa is not None and masa <= 0:
        raise HTTPException(status_code=422, detail="La masa debe ser mayor que cero")
    area = specimen.tipo_molde.area_cm2
    if area is None or float(area) <= 0:
        raise HTTPException(status_code=422, detail="El molde no tiene área para calcular compresión")
    resistencia = Decimal(str(float(carga) / float(area))).quantize(Decimal("0.01"))
    fecha_ensaye = parse_dt(data.get("fecha_ensaye")) or datetime.now(LOCAL_TZ)
    if fecha_ensaye < parse_dt(specimen.fecha_muestreo_base):
        raise HTTPException(status_code=422, detail="La fecha de ensaye no puede ser anterior al muestreo")
    edad_real = Decimal(str((fecha_ensaye - parse_dt(specimen.fecha_muestreo_base)).total_seconds() / 86400)).quantize(Decimal("0.001"))
    return {
        "tipo_ensaye": tipo,
        "fecha_ensaye": fecha_ensaye,
        "masa_kg": masa,
        "carga_maxima_kgf": carga,
        "resistencia_kg_cm2": resistencia,
        "modulo_ruptura_kg_cm2": None,
        "area_cm2": area,
        "edad_real_dias": edad_real,
    }

def approve_hash(result: m.ResultadoEnsaye) -> str:
    return sha256_data(
        {
            "especimen_id": result.especimen_id,
            "tipo_ensaye": result.tipo_ensaye.value,
            "fecha_ensaye": parse_dt(result.fecha_ensaye).isoformat(),
            "carga_maxima_kgf": str(result.carga_maxima_kgf),
            "resistencia_kg_cm2": str(result.resistencia_kg_cm2),
            "modulo_ruptura_kg_cm2": str(result.modulo_ruptura_kg_cm2),
            "edad_real_dias": str(result.edad_real_dias),
            "tipo_falla": result.tipo_falla,
        }
    )
