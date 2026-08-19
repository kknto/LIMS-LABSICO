"""imports: endpoints del dominio imports."""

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
from ..services import analyze_csv_import, execute_csv_import, import_errors_csv, preview_csv_import, serialize_import

router = APIRouter()

@router.post("/importaciones/csv/analizar")
async def analyze_csv_upload(file: UploadFile = File(...), db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    content = await file.read()
    importacion = analyze_csv_import(db, content, file.filename or "importacion.csv", user.id)
    db.commit()
    importacion = db.scalar(select(m.ImportacionCsv).options(selectinload(m.ImportacionCsv.filas)).where(m.ImportacionCsv.id == importacion.id))
    return serialize_import(importacion, include_rows=True)

@router.get("/importaciones")
def list_csv_imports(db: Session = Depends(get_db)):
    rows = db.scalars(select(m.ImportacionCsv).order_by(m.ImportacionCsv.created_at.desc())).all()
    return [serialize_import(row) for row in rows]

@router.get("/importaciones/{importacion_id}")
def get_csv_import(importacion_id: str, db: Session = Depends(get_db)):
    importacion = db.scalar(select(m.ImportacionCsv).options(selectinload(m.ImportacionCsv.filas)).where(m.ImportacionCsv.id == importacion_id))
    if not importacion:
        raise HTTPException(status_code=404, detail="Importacion no encontrada")
    return serialize_import(importacion, include_rows=True)

@router.post("/importaciones/{importacion_id}/previsualizar")
def preview_csv_import_endpoint(importacion_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    importacion = db.scalar(select(m.ImportacionCsv).options(selectinload(m.ImportacionCsv.filas)).where(m.ImportacionCsv.id == importacion_id))
    if not importacion:
        raise HTTPException(status_code=404, detail="Importacion no encontrada")
    result = preview_csv_import(db, importacion, user.id)
    db.commit()
    return result

@router.post("/importaciones/{importacion_id}/ejecutar")
def execute_csv_import_endpoint(importacion_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    importacion = db.scalar(select(m.ImportacionCsv).options(selectinload(m.ImportacionCsv.filas)).where(m.ImportacionCsv.id == importacion_id))
    if not importacion:
        raise HTTPException(status_code=404, detail="Importacion no encontrada")
    if importacion.filas_error and not any(row.estado != m.ImportacionFilaEstado.error_validacion for row in importacion.filas):
        raise HTTPException(status_code=422, detail="La importacion no tiene filas validas para ejecutar")
    result = execute_csv_import(db, importacion, user.id)
    db.commit()
    return result

@router.get("/importaciones/{importacion_id}/errores.csv")
def get_csv_import_errors(importacion_id: str, db: Session = Depends(get_db)):
    importacion = db.scalar(select(m.ImportacionCsv).options(selectinload(m.ImportacionCsv.filas)).where(m.ImportacionCsv.id == importacion_id))
    if not importacion:
        raise HTTPException(status_code=404, detail="Importacion no encontrada")
    return Response(
        content=import_errors_csv(importacion),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="errores-importacion-{importacion_id}.csv"'},
    )
