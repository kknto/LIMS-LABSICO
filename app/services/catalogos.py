"""catalogos: funciones de catalogos."""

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
from .base import LOCAL_TZ, as_enum, clean_email, clean_multiline_text, clean_phone, clean_text, create_audit, decimal_or_none, new_qr_token, normalize_text, parse_dt

def clean_cliente_payload(payload: dict, *, partial: bool = False) -> dict:
    cleaned = {}
    specs = {
        "codigo": {"max_length": 30, "upper": True},
        "razon_social": {"max_length": 200, "required": not partial},
        "rfc": {"max_length": 13, "upper": True},
        "contacto_nombre": {"max_length": 120},
    }
    for field, options in specs.items():
        if field in payload or options.get("required"):
            raw_value = payload.get(field)
            if field == "razon_social" and raw_value is None:
                raw_value = payload.get("nombre")
            cleaned[field] = clean_text(raw_value, field, **options)
    if "nombre" in payload and "razon_social" not in cleaned:
        cleaned["razon_social"] = clean_text(payload.get("nombre"), "razon_social", 200, required=not partial)
    if "contacto_email" in payload:
        cleaned["contacto_email"] = clean_email(payload.get("contacto_email"))
    if "contacto_telefono" in payload:
        cleaned["contacto_telefono"] = clean_phone(payload.get("contacto_telefono"))
    if "direccion" in payload:
        cleaned["direccion"] = clean_multiline_text(payload.get("direccion"), "direccion", 2000)
    if "is_active" in payload:
        cleaned["is_active"] = bool(payload["is_active"])
    if "local_id" in payload:
        cleaned["local_id"] = clean_text(payload.get("local_id"), "local_id", 80)
    if "id" in payload:
        cleaned["id"] = clean_text(payload.get("id"), "id", 36)
    return cleaned

def serialize_cliente(cliente: m.Cliente) -> dict:
    return {
        "id": cliente.id,
        "codigo": cliente.codigo,
        "razon_social": cliente.razon_social,
        "rfc": cliente.rfc,
        "contacto_nombre": cliente.contacto_nombre,
        "contacto_email": cliente.contacto_email,
        "contacto_telefono": cliente.contacto_telefono,
        "direccion": cliente.direccion,
        "is_active": cliente.is_active,
        "sync_version": 1,
    }

def serialize_obra(obra: m.Obra) -> dict:
    return {
        "id": obra.id,
        "cliente_id": obra.cliente_id,
        "codigo": obra.codigo,
        "nombre": obra.nombre,
        "localizacion": obra.localizacion,
        "procedencia_default": obra.procedencia_default,
        "is_active": obra.is_active,
        "sync_version": 1,
    }

def serialize_personal(personal: m.Personal) -> dict:
    return {
        "id": personal.id,
        "nombre": personal.nombre,
        "rol": personal.rol.value,
        "email": personal.email,
        "telefono": personal.telefono,
        "numero_acreditacion": personal.numero_acreditacion,
        "empresa": personal.empresa,
        "is_active": personal.is_active,
        "has_login": bool(personal.password_hash),
        "must_change_password": personal.must_change_password,
        "last_login_at": personal.last_login_at.isoformat() if personal.last_login_at else None,
        "sync_version": 1,
    }

def next_remision_folio(db: Session) -> str:
    year = datetime.now(LOCAL_TZ).year
    key = f"folio:{year}:REM:remisiones:folio_interno"
    counter = db.scalar(select(m.FolioCounter).where(m.FolioCounter.key == key).with_for_update())
    if counter is None:
        existing = db.scalars(select(m.Remision.folio_interno).where(m.Remision.folio_interno.like(f"REM-{year}-%"))).all()
        maximum = max((int(value.rsplit("-", 1)[-1]) for value in existing if value and value.rsplit("-", 1)[-1].isdigit()), default=0)
        counter = m.FolioCounter(key=key, value=maximum)
        db.add(counter)
        db.flush()
    counter.value += 1
    return f"REM-{year}-{counter.value:06d}"

def remision_sample_prefix(remision: m.Remision) -> str:
    if remision.folio_interno.startswith("REM-"):
        return f"M-{remision.folio_interno.removeprefix('REM-')}"
    return f"M-{remision.folio_interno}"

def next_codigo_muestra(db: Session, remision: m.Remision) -> str:
    prefix = remision_sample_prefix(remision)
    key = f"codigo_muestra:{remision.id}"
    counter = db.scalar(select(m.FolioCounter).where(m.FolioCounter.key == key).with_for_update())
    if counter is None:
        existing = db.scalars(select(m.MuestraCampo.codigo_muestra).where(m.MuestraCampo.remision_id == remision.id)).all()
        maximum = max((int(value.rsplit("-", 1)[-1]) for value in existing if value and value.rsplit("-", 1)[-1].isdigit()), default=0)
        counter = m.FolioCounter(key=key, value=maximum)
        db.add(counter)
        db.flush()
    counter.value += 1
    return f"{prefix}-{counter.value:02d}"

def verify_url(kind: str, token: str, public_base_url: str = "http://127.0.0.1:8001") -> str:
    compact = {"remision": "r", "muestra": "m", "especimen": "e"}.get(kind, kind)
    return f"{public_base_url.rstrip('/')}/v/{compact}/{token}"

def serialize_remision(remision: m.Remision, include_muestras: bool = False, public_base_url: str = "http://127.0.0.1:8001") -> dict:
    
    item = {
        "id": remision.id,
        "folio_interno": remision.folio_interno,
        "numero_remision": remision.numero_remision,
        "cliente_id": remision.cliente_id,
        "cliente": remision.cliente.razon_social if remision.cliente else None,
        "obra_id": remision.obra_id,
        "obra": remision.obra.nombre if remision.obra else None,
        "concretera_id": remision.concretera_id,
        "concretera": remision.concretera.nombre if remision.concretera else None,
        "camion": remision.camion,
        "volumen_m3": float(remision.volumen_m3) if remision.volumen_m3 is not None else None,
        "fecha_colado": parse_dt(remision.fecha_colado).isoformat() if remision.fecha_colado else None,
        "estado": remision.estado.value,
        "qr_token": remision.qr_token,
        "verify_url": verify_url("remision", remision.qr_token, public_base_url),
        "client_local_id": remision.client_local_id,
        "sync_version": remision.sync_version,
        "observaciones": remision.observaciones,
        "is_active": remision.is_active,
    }
    if include_muestras:
        item["muestras"] = [serialize_sample(muestra, public_base_url) for muestra in sorted(remision.muestras, key=lambda row: row.codigo_muestra or row.folio or "")]
    return item

def find_remision_duplicate(
    db: Session,
    *,
    numero_remision: str | None,
    obra_id: str,
    concretera_id: str | None,
    fecha_colado: datetime,
    exclude_id: str | None = None,
) -> m.Remision | None:
    if not numero_remision:
        return None
    target_date = fecha_colado.astimezone(LOCAL_TZ).date() if fecha_colado.tzinfo else fecha_colado.date()
    rows = db.scalars(
        select(m.Remision).where(
            m.Remision.obra_id == obra_id,
            m.Remision.numero_remision == numero_remision,
            m.Remision.is_active.is_(True),
        )
    ).all()
    for row in rows:
        if exclude_id and row.id == exclude_id:
            continue
        row_date = parse_dt(row.fecha_colado).astimezone(LOCAL_TZ).date()
        if row_date == target_date and row.concretera_id == concretera_id:
            return row
    return None

def clean_personal_payload(payload: dict, *, partial: bool = False, default_role: m.PersonalRol = m.PersonalRol.laboratorista_campo) -> dict:
    cleaned = {}
    if "nombre" in payload or not partial:
        cleaned["nombre"] = clean_text(payload.get("nombre"), "nombre", 160, required=not partial)
    if "rol" in payload or not partial:
        cleaned["rol"] = as_enum(m.PersonalRol, payload.get("rol"), default_role)
    if "email" in payload:
        cleaned["email"] = clean_email(payload.get("email"))
    if "telefono" in payload:
        cleaned["telefono"] = clean_phone(payload.get("telefono"))
    if "numero_acreditacion" in payload:
        cleaned["numero_acreditacion"] = clean_text(payload.get("numero_acreditacion"), "numero_acreditacion", 80, upper=True)
    if "empresa" in payload:
        cleaned["empresa"] = clean_text(payload.get("empresa"), "empresa", 180)
    if "is_active" in payload:
        cleaned["is_active"] = bool(payload["is_active"])
    if "local_id" in payload:
        cleaned["local_id"] = clean_text(payload.get("local_id"), "local_id", 80)
    if "id" in payload:
        cleaned["id"] = clean_text(payload.get("id"), "id", 36)
    return cleaned

def find_cliente_duplicate(db: Session, payload: dict, exclude_id: str | None = None) -> m.Cliente | None:
    codigo = normalize_text(payload.get("codigo"))
    razon = normalize_text(payload.get("razon_social") or payload.get("nombre"))
    for cliente in db.scalars(select(m.Cliente)).all():
        if exclude_id and cliente.id == exclude_id:
            continue
        if codigo and normalize_text(cliente.codigo) == codigo:
            return cliente
        if razon and normalize_text(cliente.razon_social) == razon:
            return cliente
    return None

def find_obra_duplicate(db: Session, cliente_id: str, payload: dict, exclude_id: str | None = None) -> m.Obra | None:
    codigo = normalize_text(payload.get("codigo"))
    nombre = normalize_text(payload.get("nombre"))
    for obra in db.scalars(select(m.Obra).where(m.Obra.cliente_id == cliente_id)).all():
        if exclude_id and obra.id == exclude_id:
            continue
        if codigo and normalize_text(obra.codigo) == codigo:
            return obra
        if nombre and normalize_text(obra.nombre) == nombre:
            return obra
    return None

def find_personal_duplicate(db: Session, payload: dict, exclude_id: str | None = None) -> m.Personal | None:
    email = clean_email(payload.get("email")) if payload.get("email") else None
    nombre = normalize_text(payload.get("nombre"))
    rol = payload.get("rol")
    if isinstance(rol, str):
        rol = as_enum(m.PersonalRol, rol, None)
    for person in db.scalars(select(m.Personal)).all():
        if exclude_id and person.id == exclude_id:
            continue
        if email and person.email and person.email.lower() == email:
            return person
        if nombre and normalize_text(person.nombre) == nombre and (not rol or person.rol == rol):
            return person
    return None

def create_cliente_catalog(db: Session, payload: dict, actor_id: str | None = None) -> m.Cliente:
    cleaned = clean_cliente_payload(payload)
    razon = cleaned["razon_social"]
    duplicate = find_cliente_duplicate(db, cleaned)
    if duplicate:
        raise HTTPException(status_code=409, detail="Cliente duplicado")
    cliente = m.Cliente(
        codigo=cleaned.get("codigo"),
        razon_social=razon,
        rfc=cleaned.get("rfc"),
        contacto_nombre=cleaned.get("contacto_nombre"),
        contacto_email=cleaned.get("contacto_email"),
        contacto_telefono=cleaned.get("contacto_telefono"),
        direccion=cleaned.get("direccion"),
        is_active=bool(cleaned.get("is_active", True)),
    )
    db.add(cliente)
    db.flush()
    create_audit(db, actor_id, "clientes", cliente.id, "crear", after=serialize_cliente(cliente))
    return cliente

def update_cliente_catalog(db: Session, cliente: m.Cliente, payload: dict, actor_id: str | None = None) -> m.Cliente:
    cleaned = clean_cliente_payload(payload, partial=True)
    duplicate_payload = {
        "codigo": cleaned.get("codigo", cliente.codigo),
        "razon_social": cleaned.get("razon_social", cliente.razon_social),
    }
    duplicate = find_cliente_duplicate(db, duplicate_payload, exclude_id=cliente.id)
    if duplicate:
        raise HTTPException(status_code=409, detail="Cliente duplicado")
    before = serialize_cliente(cliente)
    for field in ["codigo", "razon_social", "rfc", "contacto_nombre", "contacto_email", "contacto_telefono", "direccion"]:
        if field in cleaned:
            setattr(cliente, field, cleaned[field] or None)
    if not cliente.razon_social:
        raise HTTPException(status_code=422, detail="razon_social requerida")
    if "is_active" in cleaned:
        cliente.is_active = bool(cleaned["is_active"])
    create_audit(db, actor_id, "clientes", cliente.id, "editar", before=before, after=serialize_cliente(cliente))
    return cliente

def delete_cliente_catalog(db: Session, cliente: m.Cliente, actor_id: str | None = None, reason: str | None = None) -> m.Cliente:
    active_sample = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.cliente_id == cliente.id, m.MuestraCampo.estado != m.MuestraEstado.anulada))
    if active_sample:
        raise HTTPException(status_code=409, detail="No se puede dar de baja un cliente con muestras activas")
    before = serialize_cliente(cliente)
    cliente.is_active = False
    create_audit(db, actor_id, "clientes", cliente.id, "baja_logica", before=before, after=serialize_cliente(cliente), reason=reason)
    return cliente

def create_obra_catalog(db: Session, cliente: m.Cliente, payload: dict, actor_id: str | None = None) -> m.Obra:
    nombre = payload.get("nombre")
    if not nombre:
        raise HTTPException(status_code=422, detail="nombre requerido")
    duplicate = find_obra_duplicate(db, cliente.id, payload)
    if duplicate:
        raise HTTPException(status_code=409, detail="Obra duplicada")
    obra = m.Obra(
        cliente_id=cliente.id,
        codigo=payload.get("codigo") or None,
        nombre=nombre,
        localizacion=payload.get("localizacion") or None,
        procedencia_default=payload.get("procedencia_default") or None,
        is_active=bool(payload.get("is_active", True)),
    )
    db.add(obra)
    db.flush()
    create_audit(db, actor_id, "obras", obra.id, "crear", after=serialize_obra(obra))
    return obra

def update_obra_catalog(db: Session, obra: m.Obra, payload: dict, actor_id: str | None = None) -> m.Obra:
    duplicate_payload = {
        "codigo": payload.get("codigo", obra.codigo),
        "nombre": payload.get("nombre", obra.nombre),
    }
    duplicate = find_obra_duplicate(db, obra.cliente_id, duplicate_payload, exclude_id=obra.id)
    if duplicate:
        raise HTTPException(status_code=409, detail="Obra duplicada")
    before = serialize_obra(obra)
    for field in ["codigo", "nombre", "localizacion", "procedencia_default"]:
        if field in payload:
            setattr(obra, field, payload[field] or None)
    if not obra.nombre:
        raise HTTPException(status_code=422, detail="nombre requerido")
    if "is_active" in payload:
        obra.is_active = bool(payload["is_active"])
    create_audit(db, actor_id, "obras", obra.id, "editar", before=before, after=serialize_obra(obra))
    return obra

def delete_obra_catalog(db: Session, obra: m.Obra, actor_id: str | None = None, reason: str | None = None) -> m.Obra:
    active_sample = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.obra_id == obra.id, m.MuestraCampo.estado != m.MuestraEstado.anulada))
    if active_sample:
        raise HTTPException(status_code=409, detail="No se puede dar de baja una obra con muestras activas")
    before = serialize_obra(obra)
    obra.is_active = False
    create_audit(db, actor_id, "obras", obra.id, "baja_logica", before=before, after=serialize_obra(obra), reason=reason)
    return obra

def create_personal_catalog(db: Session, payload: dict, actor_id: str | None = None) -> m.Personal:
    cleaned = clean_personal_payload(payload)
    duplicate = find_personal_duplicate(db, cleaned)
    if duplicate:
        raise HTTPException(status_code=409, detail="Empleado duplicado")
    person = m.Personal(
        nombre=cleaned["nombre"],
        rol=cleaned["rol"],
        email=cleaned.get("email"),
        telefono=cleaned.get("telefono"),
        numero_acreditacion=cleaned.get("numero_acreditacion"),
        empresa=cleaned.get("empresa"),
        is_active=bool(cleaned.get("is_active", True)),
    )
    password = payload.get("password")
    if password:
        from .auth import set_password
        set_password(db, person, password, must_change=True)
    db.add(person)
    db.flush()
    create_audit(db, actor_id, "personal", person.id, "crear", after=serialize_personal(person))
    return person

def update_personal_catalog(db: Session, person: m.Personal, payload: dict, actor_id: str | None = None) -> m.Personal:
    cleaned = clean_personal_payload(payload, partial=True, default_role=person.rol)
    duplicate_payload = {
        "nombre": cleaned.get("nombre", person.nombre),
        "rol": cleaned.get("rol", person.rol),
        "email": cleaned.get("email", person.email),
    }
    duplicate = find_personal_duplicate(db, duplicate_payload, exclude_id=person.id)
    if duplicate:
        raise HTTPException(status_code=409, detail="Empleado duplicado")
    before = serialize_personal(person)
    for field in ["nombre", "rol", "email", "telefono", "numero_acreditacion", "empresa"]:
        if field in cleaned:
            setattr(person, field, cleaned[field] or None)
    if not person.nombre:
        raise HTTPException(status_code=422, detail="nombre requerido")
    if "is_active" in cleaned:
        person.is_active = bool(cleaned["is_active"])
    create_audit(db, actor_id, "personal", person.id, "editar", before=before, after=serialize_personal(person))
    return person

def delete_personal_catalog(db: Session, person: m.Personal, actor_id: str | None = None, reason: str | None = None) -> m.Personal:
    active_sample = db.scalar(
        select(m.MuestraCampo).where(
            (m.MuestraCampo.laboratorista_campo_id == person.id) | (m.MuestraCampo.residente_obra_id == person.id),
            m.MuestraCampo.estado != m.MuestraEstado.anulada,
        )
    )
    if active_sample:
        raise HTTPException(status_code=409, detail="No se puede dar de baja un empleado con muestras activas")
    before = serialize_personal(person)
    person.is_active = False
    create_audit(db, actor_id, "personal", person.id, "baja_logica", before=before, after=serialize_personal(person), reason=reason)
    return person

def resolve_remision_dependencies(db: Session, payload: dict, device_id: str | None = None) -> tuple[m.Cliente, m.Obra, m.Concretera | None]:
    cliente = db.get(m.Cliente, payload.get("cliente_id")) if payload.get("cliente_id") else None
    if not cliente:
        cliente = get_or_create_cliente(db, payload.get("cliente") or {}, device_id)
    if not cliente or not cliente.is_active:
        raise HTTPException(status_code=422, detail="Cliente de remision no encontrado")

    obra = db.get(m.Obra, payload.get("obra_id")) if payload.get("obra_id") else None
    if not obra and payload.get("obra_local_id"):
        server_id = resolve_sync_local_id(db, device_id, "obras", payload["obra_local_id"])
        obra = db.get(m.Obra, server_id) if server_id else None
    if not obra:
        obra = get_or_create_obra(db, cliente, payload.get("obra") or {}, device_id)
    if not obra or not obra.is_active or obra.cliente_id != cliente.id:
        raise HTTPException(status_code=422, detail="Obra de remision no encontrada")

    concretera = db.get(m.Concretera, payload.get("concretera_id")) if payload.get("concretera_id") else None
    if not concretera:
        concretera_payload = payload.get("concretera") or ({"nombre": payload.get("concretera_nombre")} if payload.get("concretera_nombre") else None)
        concretera = get_or_create_concretera(db, concretera_payload)
    return cliente, obra, concretera

def create_remision_catalog(db: Session, payload: dict, actor_id: str | None = None, device_id: str | None = None) -> m.Remision:
    cliente, obra, concretera = resolve_remision_dependencies(db, payload, device_id)
    fecha_colado = parse_dt(payload.get("fecha_colado") or payload.get("fecha_muestreo")) or datetime.now(LOCAL_TZ)
    numero_remision = clean_text(payload.get("numero_remision") or payload.get("remision"), "numero_remision", 80)
    duplicate = find_remision_duplicate(
        db,
        numero_remision=numero_remision,
        obra_id=obra.id,
        concretera_id=concretera.id if concretera else None,
        fecha_colado=fecha_colado,
    )
    if duplicate:
        raise HTTPException(status_code=409, detail={"error": "Remision duplicada para la obra, concretera y fecha", "existing_id": duplicate.id})
    remision = m.Remision(
        folio_interno=next_remision_folio(db),
        numero_remision=numero_remision,
        cliente_id=cliente.id,
        obra_id=obra.id,
        concretera_id=concretera.id if concretera else None,
        camion=clean_text(payload.get("camion"), "camion", 60),
        volumen_m3=decimal_or_none(payload.get("volumen_m3")),
        fecha_colado=fecha_colado,
        estado=as_enum(m.RemisionEstado, payload.get("estado"), m.RemisionEstado.abierta),
        qr_token=payload.get("qr_token") or new_qr_token(),
        origen_dispositivo_id=device_id or payload.get("origen_dispositivo_id"),
        client_local_id=payload.get("local_id") or payload.get("client_local_id"),
        observaciones=clean_multiline_text(payload.get("observaciones"), "observaciones", 2000),
        is_active=bool(payload.get("is_active", True)),
    )
    db.add(remision)
    db.flush()
    create_audit(db, actor_id, "remisiones", remision.id, "crear", after={"folio_interno": remision.folio_interno, "qr_token": remision.qr_token})
    return remision

def update_remision_catalog(db: Session, remision: m.Remision, payload: dict, actor_id: str | None = None, device_id: str | None = None) -> m.Remision:
    before = serialize_remision(remision)
    cliente, obra, concretera = resolve_remision_dependencies(
        db,
        {
            "cliente_id": payload.get("cliente_id", remision.cliente_id),
            "obra_id": payload.get("obra_id", remision.obra_id),
            "concretera_id": payload.get("concretera_id", remision.concretera_id),
            "cliente": payload.get("cliente"),
            "obra": payload.get("obra"),
            "concretera": payload.get("concretera"),
            "concretera_nombre": payload.get("concretera_nombre"),
        },
        device_id,
    )
    fecha_colado = parse_dt(payload.get("fecha_colado")) if "fecha_colado" in payload else remision.fecha_colado
    numero_remision = clean_text(payload.get("numero_remision"), "numero_remision", 80) if "numero_remision" in payload else remision.numero_remision
    duplicate = find_remision_duplicate(
        db,
        numero_remision=numero_remision,
        obra_id=obra.id,
        concretera_id=concretera.id if concretera else None,
        fecha_colado=parse_dt(fecha_colado),
        exclude_id=remision.id,
    )
    if duplicate:
        raise HTTPException(status_code=409, detail={"error": "Remision duplicada para la obra, concretera y fecha", "existing_id": duplicate.id})
    remision.cliente_id = cliente.id
    remision.obra_id = obra.id
    remision.concretera_id = concretera.id if concretera else None
    remision.numero_remision = numero_remision
    remision.camion = clean_text(payload.get("camion"), "camion", 60) if "camion" in payload else remision.camion
    remision.volumen_m3 = decimal_or_none(payload.get("volumen_m3")) if "volumen_m3" in payload else remision.volumen_m3
    remision.fecha_colado = fecha_colado
    remision.estado = as_enum(m.RemisionEstado, payload.get("estado"), remision.estado)
    remision.observaciones = clean_multiline_text(payload.get("observaciones"), "observaciones", 2000) if "observaciones" in payload else remision.observaciones
    if "is_active" in payload:
        remision.is_active = bool(payload["is_active"])
    remision.sync_version += 1
    create_audit(db, actor_id, "remisiones", remision.id, "editar", before=before, after=serialize_remision(remision))
    return remision

def delete_remision_catalog(db: Session, remision: m.Remision, actor_id: str | None = None, reason: str | None = None) -> m.Remision:
    active_sample = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.remision_id == remision.id, m.MuestraCampo.estado != m.MuestraEstado.anulada))
    if active_sample and not reason:
        raise HTTPException(status_code=409, detail="No se puede anular una remision con muestras activas sin motivo")
    before = serialize_remision(remision)
    remision.estado = m.RemisionEstado.anulada
    remision.is_active = False
    remision.sync_version += 1
    create_audit(db, actor_id, "remisiones", remision.id, "baja_logica", before=before, after=serialize_remision(remision), reason=reason)
    return remision

def get_or_create_remision(
    db: Session,
    payload: dict | None,
    cliente: m.Cliente,
    obra: m.Obra,
    mezcla_data: dict,
    fecha_muestreo: datetime,
    device_id: str | None = None,
) -> m.Remision:
    payload = payload or {}
    if payload.get("id"):
        found = db.get(m.Remision, payload["id"])
        if found:
            return found
    local_id = payload.get("local_id") or payload.get("client_local_id") or payload.get("remision_local_id")
    if local_id:
        server_id = resolve_sync_local_id(db, device_id, "remisiones", local_id)
        if server_id:
            found = db.get(m.Remision, server_id)
            if found:
                return found
    concretera = get_or_create_concretera(db, payload.get("concretera") or mezcla_data.get("concretera"))
    fecha_colado = parse_dt(payload.get("fecha_colado") or mezcla_data.get("fecha_colado")) or fecha_muestreo
    numero_remision = clean_text(payload.get("numero_remision") or payload.get("remision") or mezcla_data.get("remision"), "numero_remision", 80)
    duplicate = find_remision_duplicate(
        db,
        numero_remision=numero_remision,
        obra_id=obra.id,
        concretera_id=concretera.id if concretera else None,
        fecha_colado=fecha_colado,
    )
    if duplicate:
        return duplicate
    data = {
        **payload,
        "cliente_id": cliente.id,
        "obra_id": obra.id,
        "concretera_id": concretera.id if concretera else None,
        "numero_remision": numero_remision,
        "camion": payload.get("camion") or mezcla_data.get("camion"),
        "volumen_m3": payload.get("volumen_m3") or mezcla_data.get("volumen_m3"),
        "fecha_colado": fecha_colado.isoformat() if isinstance(fecha_colado, datetime) else fecha_colado,
        "local_id": local_id,
    }
    return create_remision_catalog(db, data, None, device_id)

def resolve_sync_local_id(db: Session, device_id: str | None, entity: str, local_id: str | None) -> str | None:
    if not device_id or not local_id:
        return None
    op = db.scalar(
        select(m.SyncOperation)
        .where(
            m.SyncOperation.device_id == device_id,
            m.SyncOperation.entity == entity,
            m.SyncOperation.local_id == local_id,
            m.SyncOperation.server_id.is_not(None),
        )
        .order_by(m.SyncOperation.created_at.desc())
    )
    return op.server_id if op else None

def get_or_create_personal(db: Session, data: dict | None, default_role: m.PersonalRol, device_id: str | None = None) -> m.Personal:
    data = data or {}
    person_id = data.get("id")
    if person_id:
        existing = db.get(m.Personal, person_id)
        if existing:
            return existing
    if data.get("local_id"):
        server_id = resolve_sync_local_id(db, device_id or data.get("device_id"), "personal", data["local_id"])
        if server_id:
            existing = db.get(m.Personal, server_id)
            if existing:
                return existing
    safe_data = dict(data)
    safe_data["rol"] = default_role.value
    safe_data.pop("password", None)
    cleaned = clean_personal_payload(safe_data, partial=True, default_role=default_role)
    email = cleaned.get("email")
    if email:
        existing = db.scalar(select(m.Personal).where(m.Personal.email == email))
        if existing:
            return existing
    nombre = cleaned.get("nombre") or "Sin nombre"
    existing = db.scalar(select(m.Personal).where(m.Personal.nombre == nombre, m.Personal.rol == default_role))
    if existing:
        return existing
    person = m.Personal(
        nombre=nombre,
        rol=default_role,
        email=email,
        telefono=cleaned.get("telefono"),
        numero_acreditacion=cleaned.get("numero_acreditacion"),
        empresa=cleaned.get("empresa"),
    )
    db.add(person)
    db.flush()
    return person

def get_or_create_cliente(db: Session, data: dict, device_id: str | None = None) -> m.Cliente:
    if data.get("id"):
        found = db.get(m.Cliente, data["id"])
        if found:
            return found
    if data.get("local_id"):
        server_id = resolve_sync_local_id(db, device_id, "clientes", data["local_id"])
        if server_id:
            found = db.get(m.Cliente, server_id)
            if found:
                return found
    codigo = data.get("codigo")
    if codigo:
        found = db.scalar(select(m.Cliente).where(m.Cliente.codigo == codigo))
        if found:
            return found
    razon = data.get("razon_social") or data.get("nombre") or "Cliente sin nombre"
    found = db.scalar(select(m.Cliente).where(m.Cliente.razon_social == razon))
    if found:
        return found
    duplicate = find_cliente_duplicate(db, {"codigo": codigo, "razon_social": razon})
    if duplicate:
        return duplicate
    return create_cliente_catalog(db, data, None)

def get_or_create_obra(db: Session, cliente: m.Cliente, data: dict, device_id: str | None = None) -> m.Obra:
    if data.get("id"):
        found = db.get(m.Obra, data["id"])
        if found:
            return found
    if data.get("local_id"):
        server_id = resolve_sync_local_id(db, device_id, "obras", data["local_id"])
        if server_id:
            found = db.get(m.Obra, server_id)
            if found:
                return found
    codigo = data.get("codigo")
    if codigo:
        found = db.scalar(select(m.Obra).where(m.Obra.cliente_id == cliente.id, m.Obra.codigo == codigo))
        if found:
            return found
    nombre = data.get("nombre") or "Obra sin nombre"
    found = db.scalar(select(m.Obra).where(m.Obra.cliente_id == cliente.id, m.Obra.nombre == nombre))
    if found:
        return found
    duplicate = find_obra_duplicate(db, cliente.id, {"codigo": codigo, "nombre": nombre})
    if duplicate:
        return duplicate
    return create_obra_catalog(db, cliente, data, None)

def get_or_create_concretera(db: Session, data: dict | None) -> m.Concretera | None:
    if not data:
        return None
    if data.get("id"):
        found = db.get(m.Concretera, data["id"])
        if found:
            return found
    nombre = data.get("nombre")
    if not nombre:
        return None
    found = db.scalar(select(m.Concretera).where(m.Concretera.nombre == nombre))
    if found:
        return found
    concretera = m.Concretera(nombre=nombre, planta=data.get("planta"))
    db.add(concretera)
    db.flush()
    return concretera
