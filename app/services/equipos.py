"""equipos: funciones de equipos."""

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
from .base import LOCAL_TZ, as_enum, parse_date

def get_or_create_equipo(db: Session, data: dict) -> m.EquipoLaboratorio:
    codigo = data.get("codigo")
    if not codigo:
        raise HTTPException(status_code=422, detail="El equipo requiere codigo")
    found = db.scalar(select(m.EquipoLaboratorio).where(m.EquipoLaboratorio.codigo == codigo))
    if found:
        return found
    equipo = m.EquipoLaboratorio(
        codigo=codigo,
        tipo=as_enum(m.EquipoTipo, data.get("tipo"), m.EquipoTipo.otro),
        descripcion=data.get("descripcion") or codigo,
        marca=data.get("marca"),
        modelo=data.get("modelo"),
        numero_serie=data.get("numero_serie"),
        fecha_calibracion=parse_date(data.get("fecha_calibracion")),
        fecha_vencimiento_calibracion=parse_date(data.get("fecha_vencimiento_calibracion")),
        requiere_calibracion=bool(data.get("requiere_calibracion", True)),
        certificado_url=data.get("certificado_url"),
    )
    db.add(equipo)
    db.flush()
    return equipo

def calibracion_vigente(equipo: m.EquipoLaboratorio, fecha_uso: datetime | None = None) -> bool:
    if not equipo.requiere_calibracion:
        return True
    if not equipo.fecha_vencimiento_calibracion:
        return False
    fecha = (fecha_uso or datetime.now(LOCAL_TZ)).date()
    return equipo.fecha_vencimiento_calibracion >= fecha
