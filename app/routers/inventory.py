"""inventory: endpoints del dominio inventory."""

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
from ..services import active_mold_assignment, as_enum, cancel_inventory_maintenance, close_inventory_maintenance, create_audit, create_inventory_maintenance, create_inventory_movement, get_inventory_item_by_code, get_tipo_molde, inventory_alerts, normalize_inventory_code, parse_date, parse_dt, serialize_inventory_item, serialize_maintenance

router = APIRouter()

def apply_inventory_payload(db: Session, item: m.InventarioItem, payload: dict):
    if "categoria" in payload:
        item.categoria = as_enum(m.InventarioCategoria, payload["categoria"], item.categoria)
    if "tipo_molde_codigo" in payload:
        item.tipo_molde_id = get_tipo_molde(db, payload["tipo_molde_codigo"]).id if payload.get("tipo_molde_codigo") else None
    if "ubicacion_codigo" in payload:
        ubicacion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == payload.get("ubicacion_codigo"))) if payload.get("ubicacion_codigo") else None
        item.ubicacion_actual_id = ubicacion.id if ubicacion else None
    if "estado" in payload:
        item.estado = as_enum(m.InventarioEstado, payload["estado"], item.estado)
    if "condicion" in payload:
        item.condicion = as_enum(m.InventarioCondicion, payload["condicion"], item.condicion)
    if "requiere_calibracion" in payload:
        item.requiere_calibracion = bool(payload["requiere_calibracion"])
    if "fecha_ultima_calibracion" in payload:
        item.fecha_ultima_calibracion = parse_date(payload["fecha_ultima_calibracion"])
    if "fecha_vencimiento_calibracion" in payload:
        item.fecha_vencimiento_calibracion = parse_date(payload["fecha_vencimiento_calibracion"])
    if "intervalo_calibracion_dias" in payload:
        item.intervalo_calibracion_dias = int(payload["intervalo_calibracion_dias"]) if payload["intervalo_calibracion_dias"] not in (None, "") else None
    if "certificado_url" in payload:
        item.certificado_url = payload["certificado_url"] or None
    if "proveedor_calibracion" in payload:
        item.proveedor_calibracion = payload["proveedor_calibracion"] or None
    if "observaciones" in payload:
        item.observaciones = payload["observaciones"]

@router.get("/inventario")
def list_inventory(
    categoria: str | None = None,
    estado: str | None = None,
    tipo_molde_codigo: str | None = None,
    calibration_status: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(m.InventarioItem).options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual))
    if categoria:
        query = query.where(m.InventarioItem.categoria == as_enum(m.InventarioCategoria, categoria))
    if estado:
        query = query.where(m.InventarioItem.estado == as_enum(m.InventarioEstado, estado))
    if tipo_molde_codigo:
        molde = get_tipo_molde(db, tipo_molde_codigo)
        query = query.where(m.InventarioItem.tipo_molde_id == molde.id)
    rows = [serialize_inventory_item(x) for x in db.scalars(query.order_by(m.InventarioItem.codigo)).all()]
    if calibration_status:
        rows = [row for row in rows if row["calibration_status"] == calibration_status]
    return rows

@router.get("/inventario/alertas")
def list_inventory_alerts(db: Session = Depends(get_db)):
    return inventory_alerts(db)

@router.post("/inventario")
def create_inventory_item(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    codigo = payload.get("codigo")
    if not codigo:
        raise HTTPException(status_code=422, detail="codigo requerido")
    if get_inventory_item_by_code(db, codigo):
        raise HTTPException(status_code=409, detail="Codigo de inventario duplicado")
    tipo_molde = get_tipo_molde(db, payload["tipo_molde_codigo"]) if payload.get("tipo_molde_codigo") else None
    ubicacion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == payload.get("ubicacion_codigo"))) if payload.get("ubicacion_codigo") else None
    item = m.InventarioItem(
        codigo=codigo,
        codigo_normalizado=normalize_inventory_code(codigo),
        categoria=as_enum(m.InventarioCategoria, payload.get("categoria"), m.InventarioCategoria.herramienta),
        tipo_molde_id=tipo_molde.id if tipo_molde else None,
        ubicacion_actual_id=ubicacion.id if ubicacion else None,
        estado=as_enum(m.InventarioEstado, payload.get("estado"), m.InventarioEstado.disponible),
        condicion=as_enum(m.InventarioCondicion, payload.get("condicion"), m.InventarioCondicion.bueno),
        fecha_alta=parse_dt(payload.get("fecha_alta")).date() if payload.get("fecha_alta") else None,
        observaciones=payload.get("observaciones"),
        requiere_calibracion=bool(payload.get("requiere_calibracion", False)),
        fecha_ultima_calibracion=parse_date(payload.get("fecha_ultima_calibracion")),
        fecha_vencimiento_calibracion=parse_date(payload.get("fecha_vencimiento_calibracion")),
        intervalo_calibracion_dias=int(payload["intervalo_calibracion_dias"]) if payload.get("intervalo_calibracion_dias") else None,
        certificado_url=payload.get("certificado_url"),
        proveedor_calibracion=payload.get("proveedor_calibracion"),
    )
    db.add(item)
    db.flush()
    create_inventory_movement(db, item, item.estado, user.id, "Alta de inventario", item.ubicacion_actual_id)
    create_audit(db, user.id, "inventario_items", item.id, "crear", after={"codigo": item.codigo, "estado": item.estado.value})
    db.commit()
    db.refresh(item)
    return serialize_inventory_item(
        db.scalar(select(m.InventarioItem).options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual)).where(m.InventarioItem.id == item.id))
    )

@router.patch("/inventario/{item_id}")
def patch_inventory_item(item_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    item = db.get(m.InventarioItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inventario no encontrado")
    before = serialize_inventory_item(item)
    if "codigo" in payload:
        existing = get_inventory_item_by_code(db, payload["codigo"])
        if existing and existing.id != item.id:
            raise HTTPException(status_code=409, detail="Codigo de inventario duplicado")
        item.codigo = payload["codigo"]
        item.codigo_normalizado = normalize_inventory_code(payload["codigo"])
    if "is_active" in payload:
        item.is_active = bool(payload["is_active"])
    apply_inventory_payload(db, item, payload)
    create_audit(db, user.id, "inventario_items", item.id, "editar", before=before, after=serialize_inventory_item(item))
    db.commit()
    return serialize_inventory_item(
        db.scalar(select(m.InventarioItem).options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual)).where(m.InventarioItem.id == item.id))
    )

@router.delete("/inventario/{item_id}")
def delete_inventory_item(item_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    item = db.get(m.InventarioItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inventario no encontrado")
    if active_mold_assignment(db, item.id):
        raise HTTPException(status_code=409, detail="No se puede dar de baja con asignacion activa")
    before = serialize_inventory_item(item)
    item.is_active = False
    item.fecha_baja = date.today()
    create_inventory_movement(db, item, m.InventarioEstado.baja, user.id, "Baja logica de inventario")
    create_audit(db, user.id, "inventario_items", item.id, "baja_logica", before=before, after=serialize_inventory_item(item))
    db.commit()
    return serialize_inventory_item(
        db.scalar(select(m.InventarioItem).options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual)).where(m.InventarioItem.id == item.id))
    )

@router.post("/inventario/{item_id}/movimientos")
def inventory_move(item_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    item = db.get(m.InventarioItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inventario no encontrado")
    estado = as_enum(m.InventarioEstado, payload.get("estado"), item.estado)
    ubicacion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == payload.get("ubicacion_codigo"))) if payload.get("ubicacion_codigo") else None
    if estado in {m.InventarioEstado.disponible, m.InventarioEstado.mantenimiento, m.InventarioEstado.baja}:
        active = db.scalar(select(m.AsignacionMoldeEspecimen).where(m.AsignacionMoldeEspecimen.inventario_item_id == item.id, m.AsignacionMoldeEspecimen.released_at.is_(None)))
        if active and estado != m.InventarioEstado.mantenimiento:
            raise HTTPException(status_code=409, detail="No se puede mover a ese estado con asignacion activa")
    before = {"estado": item.estado.value, "ubicacion_actual_id": item.ubicacion_actual_id}
    create_inventory_movement(db, item, estado, user.id, payload.get("motivo"), ubicacion.id if ubicacion else None)
    create_audit(db, user.id, "inventario_items", item.id, "movimiento", before=before, after={"estado": item.estado.value, "ubicacion_actual_id": item.ubicacion_actual_id}, reason=payload.get("motivo"))
    db.commit()
    return serialize_inventory_item(
        db.scalar(select(m.InventarioItem).options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual)).where(m.InventarioItem.id == item.id))
    )

@router.get("/inventario/{item_id}/mantenimientos")
def list_item_maintenances(item_id: str, db: Session = Depends(get_db)):
    item = db.get(m.InventarioItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inventario no encontrado")
    rows = db.scalars(
        select(m.MantenimientoInventario)
        .options(selectinload(m.MantenimientoInventario.inventario_item))
        .where(m.MantenimientoInventario.inventario_item_id == item.id)
        .order_by(m.MantenimientoInventario.created_at.desc())
    ).all()
    return [serialize_maintenance(row) for row in rows]

@router.post("/inventario/{item_id}/mantenimientos")
def create_item_maintenance(item_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    item = db.get(m.InventarioItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inventario no encontrado")
    row = create_inventory_maintenance(db, item, payload, user.id)
    db.commit()
    db.refresh(row)
    return serialize_maintenance(db.scalar(select(m.MantenimientoInventario).options(selectinload(m.MantenimientoInventario.inventario_item)).where(m.MantenimientoInventario.id == row.id)))

@router.patch("/mantenimientos/{maintenance_id}")
def patch_maintenance(maintenance_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    row = db.get(m.MantenimientoInventario, maintenance_id)
    if not row:
        raise HTTPException(status_code=404, detail="Mantenimiento no encontrado")
    if row.estado in {m.MantenimientoEstado.completado, m.MantenimientoEstado.cancelado}:
        raise HTTPException(status_code=409, detail="Mantenimiento cerrado")
    before = serialize_maintenance(row)
    if "tipo" in payload:
        row.tipo = as_enum(m.MantenimientoTipo, payload["tipo"], row.tipo)
    if "estado" in payload:
        row.estado = as_enum(m.MantenimientoEstado, payload["estado"], row.estado)
    for field in ["fecha_programada", "fecha_inicio", "fecha_proxima"]:
        if field in payload:
            setattr(row, field, parse_date(payload[field]))
    for field in ["proveedor", "certificado_url", "resultado", "observaciones"]:
        if field in payload:
            setattr(row, field, payload[field])
    create_audit(db, user.id, "mantenimientos_inventario", row.id, "editar", before=before, after=serialize_maintenance(row))
    db.commit()
    return serialize_maintenance(db.scalar(select(m.MantenimientoInventario).options(selectinload(m.MantenimientoInventario.inventario_item)).where(m.MantenimientoInventario.id == row.id)))

@router.post("/mantenimientos/{maintenance_id}/cerrar")
def close_maintenance(maintenance_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    row = db.scalar(select(m.MantenimientoInventario).options(selectinload(m.MantenimientoInventario.inventario_item)).where(m.MantenimientoInventario.id == maintenance_id))
    if not row:
        raise HTTPException(status_code=404, detail="Mantenimiento no encontrado")
    close_inventory_maintenance(db, row, payload, user.id)
    db.commit()
    return serialize_maintenance(db.scalar(select(m.MantenimientoInventario).options(selectinload(m.MantenimientoInventario.inventario_item)).where(m.MantenimientoInventario.id == row.id)))

@router.post("/mantenimientos/{maintenance_id}/cancelar")
def cancel_maintenance(maintenance_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio})
    row = db.scalar(select(m.MantenimientoInventario).options(selectinload(m.MantenimientoInventario.inventario_item)).where(m.MantenimientoInventario.id == maintenance_id))
    if not row:
        raise HTTPException(status_code=404, detail="Mantenimiento no encontrado")
    cancel_inventory_maintenance(db, row, payload, user.id)
    db.commit()
    return serialize_maintenance(db.scalar(select(m.MantenimientoInventario).options(selectinload(m.MantenimientoInventario.inventario_item)).where(m.MantenimientoInventario.id == row.id)))
