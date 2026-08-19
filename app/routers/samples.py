"""samples: endpoints del dominio samples."""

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
from .deps import PUBLIC_BASE_URL, actor, require_role, sample_options
from ..services import LOCAL_TZ, create_audit, create_sample_from_payload, serialize_sample

router = APIRouter()

@router.post("/remisiones/{remision_id}/muestras")
def create_remision_muestra(remision_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    remision = db.scalar(select(m.Remision).options(selectinload(m.Remision.cliente), selectinload(m.Remision.obra), selectinload(m.Remision.concretera)).where(m.Remision.id == remision_id))
    if not remision or not remision.is_active:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    data = dict(payload)
    data["remision"] = {"id": remision.id}
    data["cliente"] = {"id": remision.cliente_id}
    data["obra"] = {"id": remision.obra_id}
    mezcla = dict(data.get("mezcla") or {})
    mezcla.setdefault("remision", remision.numero_remision)
    mezcla.setdefault("camion", remision.camion)
    mezcla.setdefault("volumen_m3", float(remision.volumen_m3) if remision.volumen_m3 is not None else None)
    if remision.concretera:
        mezcla.setdefault("concretera", {"id": remision.concretera_id, "nombre": remision.concretera.nombre})
    data["mezcla"] = mezcla
    muestra = create_sample_from_payload(db, data, data.get("device_id"), user.id)
    db.commit()
    muestra = db.scalar(select(m.MuestraCampo).options(*sample_options()).where(m.MuestraCampo.id == muestra.id))
    return serialize_sample(muestra, PUBLIC_BASE_URL)

@router.post("/muestras")
def create_muestra(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo})
    muestra = create_sample_from_payload(db, payload, payload.get("device_id"), user.id)
    db.commit()
    db.refresh(muestra)
    return serialize_sample(db.scalar(select(m.MuestraCampo).options(*sample_options()).where(m.MuestraCampo.id == muestra.id)), PUBLIC_BASE_URL)

@router.get("/muestras")
def list_muestras(db: Session = Depends(get_db)):
    rows = db.scalars(select(m.MuestraCampo).options(*sample_options()).order_by(m.MuestraCampo.created_at.desc())).all()
    return [serialize_sample(x, PUBLIC_BASE_URL) for x in rows]

@router.get("/muestras/{sample_id}")
def get_muestra(sample_id: str, db: Session = Depends(get_db)):
    muestra = db.scalar(select(m.MuestraCampo).options(*sample_options()).where(m.MuestraCampo.id == sample_id))
    if not muestra:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    return serialize_sample(muestra, PUBLIC_BASE_URL)

@router.post("/muestras/{sample_id}/cerrar")
def close_muestra(sample_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    muestra = db.get(m.MuestraCampo, sample_id)
    if not muestra:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    if muestra.estado == m.MuestraEstado.anulada:
        raise HTTPException(status_code=409, detail="Muestra anulada")
    before = {"estado": muestra.estado.value}
    muestra.estado = m.MuestraEstado.cerrada_en_campo
    muestra.closed_at = datetime.now(LOCAL_TZ)
    muestra.sync_version += 1
    create_audit(db, user.id, "muestras_campo", muestra.id, "cerrar", before=before, after={"estado": muestra.estado.value})
    db.commit()
    return {"id": muestra.id, "estado": muestra.estado.value}

@router.post("/muestras/{sample_id}/anular")
def cancel_muestra(sample_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    muestra = db.get(m.MuestraCampo, sample_id)
    if not muestra:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    before = {"estado": muestra.estado.value}
    muestra.estado = m.MuestraEstado.anulada
    muestra.sync_version += 1
    create_audit(db, user.id, "muestras_campo", muestra.id, "anular", before=before, after={"estado": muestra.estado.value}, reason=payload.get("reason"))
    db.commit()
    return {"id": muestra.id, "estado": muestra.estado.value}
