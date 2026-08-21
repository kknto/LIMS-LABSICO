"""catalogs: endpoints del dominio catalogs."""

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
from .deps import PUBLIC_BASE_URL, actor, require_role
from ..services import as_enum, calibracion_vigente, create_audit, create_cliente_catalog, create_obra_catalog, create_personal_catalog, create_remision_catalog, delete_cliente_catalog, delete_obra_catalog, delete_personal_catalog, delete_remision_catalog, get_or_create_personal, inventory_availability, seed_catalogs, serialize_cliente, serialize_inventory_item, serialize_obra, serialize_personal, serialize_remision, update_cliente_catalog, update_obra_catalog, update_personal_catalog, update_remision_catalog

router = APIRouter()

@router.post("/auth/login")
def login(payload: dict, db: Session = Depends(get_db)):
    role = as_enum(m.PersonalRol, payload.get("rol"), m.PersonalRol.laboratorista_campo)
    user = get_or_create_personal(db, payload, role)
    db.commit()
    return {"access_token": f"dev-token:{user.id}", "user": {"id": user.id, "email": user.email, "rol": user.rol.value}}

@router.get("/catalogs/bootstrap")
def catalogs_bootstrap(db: Session = Depends(get_db)):
    seed_catalogs(db)
    return {
        "tipos_molde": [{"id": x.id, "codigo": x.codigo, "familia": x.familia.value, "descripcion": x.descripcion} for x in db.scalars(select(m.TipoMolde)).all()],
        "ubicaciones": [{"id": x.id, "codigo": x.codigo, "tipo": x.tipo.value, "descripcion": x.descripcion} for x in db.scalars(select(m.UbicacionLaboratorio)).all()],
        "equipos": [{"id": x.id, "codigo": x.codigo, "tipo": x.tipo.value, "calibracion_vigente": calibracion_vigente(x)} for x in db.scalars(select(m.EquipoLaboratorio)).all()],
        "inventario_disponible": [
            serialize_inventory_item(x)
            for x in db.scalars(
                select(m.InventarioItem)
                .options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual))
                .where(m.InventarioItem.estado == m.InventarioEstado.disponible, m.InventarioItem.is_active.is_(True))
                .order_by(m.InventarioItem.codigo)
            ).all()
            if inventory_availability(x)[0]
        ],
        "reglas_edad": [{"tipo_ensaye": x.tipo_ensaye.value, "edad_dias": x.edad_dias, "tolerancia_despues_min": x.tolerancia_despues_min} for x in db.scalars(select(m.ReglaEdadEnsaye)).all()],
    }

@router.get("/clientes")
def list_clientes(include_inactive: bool = False, include_obras: bool = True, db: Session = Depends(get_db)):
    query = select(m.Cliente).options(selectinload(m.Cliente.obras)).order_by(m.Cliente.razon_social)
    if not include_inactive:
        query = query.where(m.Cliente.is_active.is_(True))
    rows = []
    for cliente in db.scalars(query).all():
        item = serialize_cliente(cliente)
        if include_obras:
            item["obras"] = [
                serialize_obra(obra)
                for obra in sorted(cliente.obras, key=lambda row: row.nombre)
                if include_inactive or obra.is_active
            ]
        rows.append(item)
    return rows

@router.post("/clientes")
def create_cliente(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    cliente = create_cliente_catalog(db, payload, user.id)
    db.commit()
    db.refresh(cliente)
    return serialize_cliente(cliente)

@router.patch("/clientes/{cliente_id}")
def patch_cliente(cliente_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    cliente = db.get(m.Cliente, cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    update_cliente_catalog(db, cliente, payload, user.id)
    db.commit()
    db.refresh(cliente)
    return serialize_cliente(cliente)

@router.delete("/clientes/{cliente_id}")
def delete_cliente(cliente_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    cliente = db.get(m.Cliente, cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    delete_cliente_catalog(db, cliente, user.id, "Baja logica desde Muestreo")
    db.commit()
    return serialize_cliente(cliente)

@router.get("/clientes/{cliente_id}/obras")
def list_cliente_obras(cliente_id: str, include_inactive: bool = False, db: Session = Depends(get_db)):
    cliente = db.get(m.Cliente, cliente_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    query = select(m.Obra).where(m.Obra.cliente_id == cliente.id).order_by(m.Obra.nombre)
    if not include_inactive:
        query = query.where(m.Obra.is_active.is_(True))
    return [serialize_obra(obra) for obra in db.scalars(query).all()]

@router.post("/clientes/{cliente_id}/obras")
def create_obra(cliente_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    cliente = db.get(m.Cliente, cliente_id)
    if not cliente or not cliente.is_active:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    obra = create_obra_catalog(db, cliente, payload, user.id)
    db.commit()
    db.refresh(obra)
    return serialize_obra(obra)

@router.patch("/obras/{obra_id}")
def patch_obra(obra_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    obra = db.get(m.Obra, obra_id)
    if not obra:
        raise HTTPException(status_code=404, detail="Obra no encontrada")
    update_obra_catalog(db, obra, payload, user.id)
    db.commit()
    db.refresh(obra)
    return serialize_obra(obra)

@router.delete("/obras/{obra_id}")
def delete_obra(obra_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    obra = db.get(m.Obra, obra_id)
    if not obra:
        raise HTTPException(status_code=404, detail="Obra no encontrada")
    delete_obra_catalog(db, obra, user.id, "Baja logica desde Muestreo")
    db.commit()
    return serialize_obra(obra)

@router.get("/personal")
def list_personal(include_inactive: bool = False, rol: str | None = None, db: Session = Depends(get_db)):
    query = select(m.Personal).order_by(m.Personal.nombre)
    if not include_inactive:
        query = query.where(m.Personal.is_active.is_(True))
    if rol:
        roles = [as_enum(m.PersonalRol, item.strip(), None) for item in rol.split(",") if item.strip()]
        roles = [item for item in roles if item]
        if roles:
            query = query.where(m.Personal.rol.in_(roles))
    return [serialize_personal(person) for person in db.scalars(query).all()]

@router.post("/personal")
def create_personal(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    person = create_personal_catalog(db, payload, user.id)
    db.commit()
    db.refresh(person)
    return serialize_personal(person)

@router.patch("/personal/{person_id}")
def patch_personal(person_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    person = db.get(m.Personal, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    update_personal_catalog(db, person, payload, user.id)
    db.commit()
    db.refresh(person)
    return serialize_personal(person)

@router.patch("/personal/{person_id}/password")
def reset_personal_password(person_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador})
    person = db.get(m.Personal, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    new_password = payload.get("password")
    must_change = bool(payload.get("must_change_password", True))
    if not new_password:
        raise HTTPException(status_code=422, detail="password requerido")
    from ..services.auth import set_password
    try:
        set_password(db, person, new_password, must_change=must_change)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    create_audit(db, user.id, "personal", person.id, "reset_password", reason="Restablecimiento de credenciales")
    db.commit()
    db.refresh(person)
    return serialize_personal(person)

@router.delete("/personal/{person_id}")
def delete_personal(person_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    person = db.get(m.Personal, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    delete_personal_catalog(db, person, user.id, "Baja logica desde Muestreo")
    db.commit()
    db.refresh(person)
    return serialize_personal(person)

@router.get("/remisiones")
def list_remisiones(include_inactive: bool = False, db: Session = Depends(get_db)):
    query = (
        select(m.Remision)
        .options(selectinload(m.Remision.cliente), selectinload(m.Remision.obra), selectinload(m.Remision.concretera), selectinload(m.Remision.muestras))
        .order_by(m.Remision.created_at.desc())
    )
    if not include_inactive:
        query = query.where(m.Remision.is_active.is_(True))
    return [serialize_remision(remision, public_base_url=PUBLIC_BASE_URL) for remision in db.scalars(query).all()]

@router.post("/remisiones")
def create_remision(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    remision = create_remision_catalog(db, payload, user.id, payload.get("device_id"))
    db.commit()
    db.refresh(remision)
    remision = db.scalar(
        select(m.Remision)
        .options(selectinload(m.Remision.cliente), selectinload(m.Remision.obra), selectinload(m.Remision.concretera), selectinload(m.Remision.muestras))
        .where(m.Remision.id == remision.id)
    )
    return serialize_remision(remision, public_base_url=PUBLIC_BASE_URL)

@router.get("/remisiones/{remision_id}")
def get_remision(remision_id: str, db: Session = Depends(get_db)):
    remision = db.scalar(
        select(m.Remision)
        .options(selectinload(m.Remision.cliente), selectinload(m.Remision.obra), selectinload(m.Remision.concretera), selectinload(m.Remision.muestras))
        .where(m.Remision.id == remision_id)
    )
    if not remision:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    return serialize_remision(remision, public_base_url=PUBLIC_BASE_URL)

@router.patch("/remisiones/{remision_id}")
def patch_remision(remision_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    remision = db.get(m.Remision, remision_id)
    if not remision:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    update_remision_catalog(db, remision, payload, user.id, payload.get("device_id"))
    db.commit()
    db.refresh(remision)
    return serialize_remision(remision, public_base_url=PUBLIC_BASE_URL)

@router.delete("/remisiones/{remision_id}")
def delete_remision(remision_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    remision = db.get(m.Remision, remision_id)
    if not remision:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    delete_remision_catalog(db, remision, user.id, "Anulacion solicitada desde Muestreo")
    db.commit()
    db.refresh(remision)
    return serialize_remision(remision, public_base_url=PUBLIC_BASE_URL)
