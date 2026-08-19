"""inventario: funciones de inventario."""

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
from .base import LOCAL_TZ, as_enum, create_audit, normalize_inventory_code, parse_date

def calibration_status(item: m.InventarioItem, today: date | None = None) -> dict:
    today = today or date.today()
    if not item.requiere_calibracion:
        return {"estado": "no_requiere", "dias_para_vencer": None}
    if not item.fecha_vencimiento_calibracion:
        return {"estado": "sin_fecha", "dias_para_vencer": None}
    days = (item.fecha_vencimiento_calibracion - today).days
    if days < 0:
        return {"estado": "vencida", "dias_para_vencer": days}
    if days <= 30:
        return {"estado": "por_vencer", "dias_para_vencer": days}
    return {"estado": "vigente", "dias_para_vencer": days}

def inventory_availability(item: m.InventarioItem, today: date | None = None) -> tuple[bool, str | None]:
    if not item.is_active or item.estado == m.InventarioEstado.baja:
        return False, "baja"
    if item.estado != m.InventarioEstado.disponible:
        return False, "estado_no_disponible"
    if item.condicion != m.InventarioCondicion.bueno:
        return False, "condicion_no_apta"
    calibration = calibration_status(item, today)
    if calibration["estado"] in {"vencida", "sin_fecha"}:
        return False, f"calibracion_{calibration['estado']}"
    return True, None

def serialize_inventory_item(item: m.InventarioItem) -> dict:
    calibration = calibration_status(item)
    is_available, unavailable_reason = inventory_availability(item)
    return {
        "id": item.id,
        "codigo": item.codigo,
        "codigo_normalizado": item.codigo_normalizado,
        "categoria": item.categoria.value,
        "estado": item.estado.value,
        "condicion": item.condicion.value,
        "tipo_molde_codigo": item.tipo_molde.codigo if item.tipo_molde else None,
        "ubicacion_codigo": item.ubicacion_actual.codigo if item.ubicacion_actual else None,
        "requiere_calibracion": item.requiere_calibracion,
        "fecha_ultima_calibracion": item.fecha_ultima_calibracion.isoformat() if item.fecha_ultima_calibracion else None,
        "fecha_vencimiento_calibracion": item.fecha_vencimiento_calibracion.isoformat() if item.fecha_vencimiento_calibracion else None,
        "intervalo_calibracion_dias": item.intervalo_calibracion_dias,
        "certificado_url": item.certificado_url,
        "proveedor_calibracion": item.proveedor_calibracion,
        "calibration_status": calibration["estado"],
        "dias_para_vencer": calibration["dias_para_vencer"],
        "disponible_uso": is_available,
        "motivo_no_disponible": unavailable_reason,
        "is_active": item.is_active,
        "observaciones": item.observaciones,
    }

def serialize_maintenance(row: m.MantenimientoInventario) -> dict:
    return {
        "id": row.id,
        "inventario_item_id": row.inventario_item_id,
        "inventario_codigo": row.inventario_item.codigo if row.inventario_item else None,
        "tipo": row.tipo.value,
        "estado": row.estado.value,
        "fecha_programada": row.fecha_programada.isoformat() if row.fecha_programada else None,
        "fecha_inicio": row.fecha_inicio.isoformat() if row.fecha_inicio else None,
        "fecha_cierre": row.fecha_cierre.isoformat() if row.fecha_cierre else None,
        "fecha_proxima": row.fecha_proxima.isoformat() if row.fecha_proxima else None,
        "responsable_id": row.responsable_id,
        "proveedor": row.proveedor,
        "certificado_url": row.certificado_url,
        "resultado": row.resultado,
        "observaciones": row.observaciones,
    }

def get_inventory_item_by_code(db: Session, codigo: str) -> m.InventarioItem | None:
    return db.scalar(select(m.InventarioItem).where(m.InventarioItem.codigo_normalizado == normalize_inventory_code(codigo)))

def active_mold_assignment(db: Session, item_id: str) -> m.AsignacionMoldeEspecimen | None:
    return db.scalar(
        select(m.AsignacionMoldeEspecimen).where(
            m.AsignacionMoldeEspecimen.inventario_item_id == item_id,
            m.AsignacionMoldeEspecimen.released_at.is_(None),
        )
    )

def validate_inventory_for_specimens(db: Session, specimens: list[dict]) -> list[dict]:
    conflicts: list[dict] = []
    seen: set[str] = set()
    for idx, specimen_data in enumerate(specimens, start=1):
        code = specimen_data.get("inventario_item_codigo")
        if not code:
            continue
        normalized = normalize_inventory_code(code)
        if normalized in seen:
            conflicts.append({"index": idx, "inventario_item_codigo": code, "error": "molde_duplicado_en_muestra"})
            continue
        seen.add(normalized)
        item = get_inventory_item_by_code(db, code)
        if not item:
            conflicts.append({"index": idx, "inventario_item_codigo": code, "error": "molde_no_existe"})
            continue
        is_available, reason = inventory_availability(item)
        if not is_available:
            detail = {"index": idx, "inventario_item_codigo": code, "error": "molde_no_disponible", "estado": item.estado.value, "motivo": reason}
            if item.condicion != m.InventarioCondicion.bueno:
                detail["condicion"] = item.condicion.value
            if reason and reason.startswith("calibracion_"):
                detail["calibration_status"] = calibration_status(item)["estado"]
            conflicts.append(detail)
            continue
        if active_mold_assignment(db, item.id):
            conflicts.append({"index": idx, "inventario_item_codigo": code, "error": "molde_con_asignacion_activa"})
            continue
        tipo_codigo = specimen_data.get("tipo_molde_codigo")
        if tipo_codigo and item.tipo_molde and item.tipo_molde.codigo != tipo_codigo:
            conflicts.append({"index": idx, "inventario_item_codigo": code, "error": "molde_incompatible", "tipo_molde_codigo": item.tipo_molde.codigo})
    return conflicts

def create_inventory_movement(
    db: Session,
    item: m.InventarioItem,
    estado_nuevo: m.InventarioEstado,
    responsable_id: str | None,
    motivo: str | None = None,
    ubicacion_nueva_id: str | None = None,
):
    db.add(
        m.MovimientoInventario(
            inventario_item_id=item.id,
            estado_anterior=item.estado,
            estado_nuevo=estado_nuevo,
            ubicacion_anterior_id=item.ubicacion_actual_id,
            ubicacion_nueva_id=ubicacion_nueva_id if ubicacion_nueva_id is not None else item.ubicacion_actual_id,
            responsable_id=responsable_id,
            motivo=motivo,
        )
    )
    item.estado = estado_nuevo
    if ubicacion_nueva_id is not None:
        item.ubicacion_actual_id = ubicacion_nueva_id

def assign_inventory_mold(
    db: Session,
    item: m.InventarioItem,
    specimen: m.Especimen,
    sample: m.MuestraCampo,
    assigned_by_id: str | None,
):
    is_available, reason = inventory_availability(item)
    if not is_available or active_mold_assignment(db, item.id):
        raise HTTPException(status_code=409, detail=f"Molde fisico no disponible: {item.codigo}")
    if item.tipo_molde_id and item.tipo_molde_id != specimen.tipo_molde_id:
        raise HTTPException(status_code=409, detail=f"Molde fisico incompatible: {item.codigo}")
    db.add(
        m.AsignacionMoldeEspecimen(
            inventario_item_id=item.id,
            especimen_id=specimen.id,
            muestra_id=sample.id,
            assigned_by_id=assigned_by_id,
        )
    )
    create_inventory_movement(db, item, m.InventarioEstado.reservado_campo, assigned_by_id, f"Asignado a especimen {specimen.codigo_fisico}")
    create_audit(
        db,
        assigned_by_id,
        "inventario_items",
        item.id,
        "asignar_molde",
        before={"estado": m.InventarioEstado.disponible.value},
        after={"estado": m.InventarioEstado.reservado_campo.value, "especimen_id": specimen.id, "muestra_id": sample.id},
    )

def release_inventory_mold(
    db: Session,
    specimen: m.Especimen,
    released_by_id: str | None,
    next_state: m.InventarioEstado = m.InventarioEstado.disponible,
    reason: str | None = None,
) -> m.InventarioItem:
    assignment = db.scalar(
        select(m.AsignacionMoldeEspecimen).where(
            m.AsignacionMoldeEspecimen.especimen_id == specimen.id,
            m.AsignacionMoldeEspecimen.released_at.is_(None),
        )
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="El especimen no tiene molde activo asignado")
    if next_state not in {m.InventarioEstado.disponible, m.InventarioEstado.en_limpieza, m.InventarioEstado.mantenimiento, m.InventarioEstado.baja}:
        raise HTTPException(status_code=422, detail="Estado de liberacion no permitido")
    item = assignment.inventario_item
    assignment.released_at = datetime.now(LOCAL_TZ)
    assignment.released_by_id = released_by_id
    assignment.release_reason = reason
    create_inventory_movement(db, item, next_state, released_by_id, reason or f"Liberado desde especimen {specimen.codigo_fisico}")
    create_audit(
        db,
        released_by_id,
        "inventario_items",
        item.id,
        "liberar_molde",
        before={"estado": item.estado.value, "especimen_id": specimen.id},
        after={"estado": next_state.value},
        reason=reason,
    )
    return item

def create_inventory_maintenance(db: Session, item: m.InventarioItem, payload: dict, actor_id: str | None) -> m.MantenimientoInventario:
    maintenance = m.MantenimientoInventario(
        inventario_item_id=item.id,
        tipo=as_enum(m.MantenimientoTipo, payload.get("tipo"), m.MantenimientoTipo.preventivo),
        estado=as_enum(m.MantenimientoEstado, payload.get("estado"), m.MantenimientoEstado.programado),
        fecha_programada=parse_date(payload.get("fecha_programada")) or date.today(),
        fecha_inicio=parse_date(payload.get("fecha_inicio")),
        fecha_proxima=parse_date(payload.get("fecha_proxima")),
        responsable_id=actor_id,
        proveedor=payload.get("proveedor"),
        certificado_url=payload.get("certificado_url"),
        resultado=payload.get("resultado"),
        observaciones=payload.get("observaciones"),
    )
    db.add(maintenance)
    if maintenance.estado == m.MantenimientoEstado.en_proceso:
        create_inventory_movement(db, item, m.InventarioEstado.mantenimiento, actor_id, payload.get("motivo") or f"{maintenance.tipo.value} en proceso")
    db.flush()
    create_audit(
        db,
        actor_id,
        "mantenimientos_inventario",
        maintenance.id,
        "crear",
        after={"inventario_item_id": item.id, "tipo": maintenance.tipo.value, "estado": maintenance.estado.value},
    )
    return maintenance

def close_inventory_maintenance(db: Session, maintenance: m.MantenimientoInventario, payload: dict, actor_id: str | None) -> m.MantenimientoInventario:
    if maintenance.estado in {m.MantenimientoEstado.completado, m.MantenimientoEstado.cancelado}:
        raise HTTPException(status_code=409, detail="Mantenimiento ya cerrado")
    item = maintenance.inventario_item
    before = {"estado": maintenance.estado.value, "inventario_estado": item.estado.value}
    maintenance.estado = m.MantenimientoEstado.completado
    maintenance.fecha_cierre = parse_date(payload.get("fecha_cierre")) or date.today()
    maintenance.fecha_inicio = maintenance.fecha_inicio or parse_date(payload.get("fecha_inicio")) or maintenance.fecha_cierre
    maintenance.fecha_proxima = parse_date(payload.get("fecha_proxima")) or maintenance.fecha_proxima
    maintenance.proveedor = payload.get("proveedor", maintenance.proveedor)
    maintenance.certificado_url = payload.get("certificado_url", maintenance.certificado_url)
    maintenance.resultado = payload.get("resultado", maintenance.resultado)
    maintenance.observaciones = payload.get("observaciones", maintenance.observaciones)

    next_state = as_enum(m.InventarioEstado, payload.get("estado_inventario"), m.InventarioEstado.disponible)
    if next_state not in {m.InventarioEstado.disponible, m.InventarioEstado.en_limpieza, m.InventarioEstado.mantenimiento, m.InventarioEstado.baja}:
        raise HTTPException(status_code=422, detail="Estado final de inventario no permitido")
    if maintenance.tipo == m.MantenimientoTipo.calibracion:
        item.requiere_calibracion = True
        item.fecha_ultima_calibracion = parse_date(payload.get("fecha_ultima_calibracion")) or maintenance.fecha_cierre
        if payload.get("fecha_vencimiento_calibracion"):
            item.fecha_vencimiento_calibracion = parse_date(payload["fecha_vencimiento_calibracion"])
        elif payload.get("intervalo_calibracion_dias") or item.intervalo_calibracion_dias:
            interval = int(payload.get("intervalo_calibracion_dias") or item.intervalo_calibracion_dias)
            item.fecha_vencimiento_calibracion = item.fecha_ultima_calibracion + timedelta(days=interval)
        item.intervalo_calibracion_dias = int(payload.get("intervalo_calibracion_dias") or item.intervalo_calibracion_dias or 0) or item.intervalo_calibracion_dias
        item.certificado_url = maintenance.certificado_url or item.certificado_url
        item.proveedor_calibracion = maintenance.proveedor or item.proveedor_calibracion
        item.condicion = m.InventarioCondicion.bueno
    create_inventory_movement(db, item, next_state, actor_id, payload.get("motivo") or f"Cierre de {maintenance.tipo.value}")
    create_audit(
        db,
        actor_id,
        "mantenimientos_inventario",
        maintenance.id,
        "cerrar",
        before=before,
        after={
            "estado": maintenance.estado.value,
            "inventario_estado": item.estado.value,
            "fecha_vencimiento_calibracion": item.fecha_vencimiento_calibracion.isoformat() if item.fecha_vencimiento_calibracion else None,
        },
        reason=payload.get("motivo"),
    )
    return maintenance

def cancel_inventory_maintenance(db: Session, maintenance: m.MantenimientoInventario, payload: dict, actor_id: str | None) -> m.MantenimientoInventario:
    if maintenance.estado in {m.MantenimientoEstado.completado, m.MantenimientoEstado.cancelado}:
        raise HTTPException(status_code=409, detail="Mantenimiento ya cerrado")
    before = {"estado": maintenance.estado.value}
    maintenance.estado = m.MantenimientoEstado.cancelado
    maintenance.observaciones = payload.get("observaciones", maintenance.observaciones)
    create_audit(db, actor_id, "mantenimientos_inventario", maintenance.id, "cancelar", before=before, after={"estado": maintenance.estado.value}, reason=payload.get("motivo"))
    return maintenance

def inventory_alerts(db: Session, today: date | None = None) -> list[dict]:
    today = today or date.today()
    alerts: list[dict] = []
    items = db.scalars(
        select(m.InventarioItem)
        .options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual))
        .where(m.InventarioItem.is_active.is_(True))
    ).all()
    for item in items:
        calibration = calibration_status(item, today)
        if calibration["estado"] == "vencida":
            alerts.append(
                {
                    "tipo": "calibracion_vencida",
                    "severidad": "critica",
                    "inventario_item_id": item.id,
                    "codigo": item.codigo,
                    "mensaje": f"Calibracion vencida de {item.codigo}.",
                    "dias_para_vencer": calibration["dias_para_vencer"],
                }
            )
        elif calibration["estado"] == "por_vencer":
            alerts.append(
                {
                    "tipo": "calibracion_proxima_vencer",
                    "severidad": "media",
                    "inventario_item_id": item.id,
                    "codigo": item.codigo,
                    "mensaje": f"Calibracion proxima a vencer de {item.codigo}.",
                    "dias_para_vencer": calibration["dias_para_vencer"],
                }
            )
        elif calibration["estado"] == "sin_fecha":
            alerts.append(
                {
                    "tipo": "calibracion_sin_fecha",
                    "severidad": "alta",
                    "inventario_item_id": item.id,
                    "codigo": item.codigo,
                    "mensaje": f"{item.codigo} requiere calibracion sin vencimiento registrado.",
                    "dias_para_vencer": None,
                }
            )

    maintenances = db.scalars(
        select(m.MantenimientoInventario)
        .where(
            m.MantenimientoInventario.estado.in_([m.MantenimientoEstado.programado, m.MantenimientoEstado.en_proceso]),
            m.MantenimientoInventario.fecha_programada.is_not(None),
            m.MantenimientoInventario.fecha_programada < today,
        )
    ).all()
    for maintenance in maintenances:
        alerts.append(
            {
                "tipo": "mantenimiento_vencido",
                "severidad": "alta",
                "inventario_item_id": maintenance.inventario_item_id,
                "codigo": maintenance.inventario_item.codigo if maintenance.inventario_item else None,
                "mensaje": f"Mantenimiento vencido de {maintenance.inventario_item.codigo if maintenance.inventario_item else maintenance.inventario_item_id}.",
                "mantenimiento_id": maintenance.id,
            }
        )

    available_molds = db.scalars(
        select(m.InventarioItem).where(
            m.InventarioItem.categoria.in_([m.InventarioCategoria.molde_cilindro, m.InventarioCategoria.molde_viga]),
            m.InventarioItem.is_active.is_(True),
        )
    ).all()
    usable = [item for item in available_molds if inventory_availability(item, today)[0]]
    if len(usable) < 4:
        alerts.append(
            {
                "tipo": "inventario_insuficiente",
                "severidad": "alta",
                "mensaje": "Hay menos de 4 moldes disponibles para una captura operativa.",
                "disponibles": len(usable),
            }
        )
    return alerts

def get_tipo_molde(db: Session, codigo: str) -> m.TipoMolde:
    molde = db.scalar(select(m.TipoMolde).where(m.TipoMolde.codigo == codigo))
    if not molde:
        raise HTTPException(status_code=422, detail=f"Tipo de molde no existe: {codigo}")
    return molde
