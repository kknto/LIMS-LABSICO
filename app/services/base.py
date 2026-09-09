"""base: funciones de base."""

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

LOCAL_TZ = ZoneInfo("America/Cancun")
REPORT_DIR = Path("data/reports")
PHONE_ALLOWED_RE = re.compile(r"^[0-9+\-\s().]{7,30}$")
EMAIL_BASIC_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def parse_dt(value: str | datetime | None) -> datetime | None:
    if value is None:
        return value
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=LOCAL_TZ)
    text_value = str(value).strip()
    if not text_value:
        return None
    normalized = text_value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        parsed = None
        for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
            try:
                parsed = datetime.strptime(text_value, fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            raise
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=LOCAL_TZ)
    return parsed

def parse_date(value: str | date | None) -> date | None:
    if value is None or isinstance(value, date):
        return value
    try:
        return date.fromisoformat(value)
    except ValueError:
        parsed = parse_dt(value)
        return parsed.date() if parsed else None

def decimal_or_none(value):
    if value is None or value == "":
        return None
    text_value = str(value).strip()
    if "," in text_value and "." not in text_value:
        text_value = text_value.replace(",", ".")
    else:
        text_value = text_value.replace(",", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text_value)
    if not match:
        return None
    return Decimal(match.group(0))

def stable_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def sha256_data(data: dict | bytes | str) -> str:
    if isinstance(data, dict):
        payload = stable_json(data).encode("utf-8")
    elif isinstance(data, str):
        payload = data.encode("utf-8")
    else:
        payload = data
    return hashlib.sha256(payload).hexdigest()

def as_enum(enum_cls, value, default=None):
    if value is None:
        return default
    if isinstance(value, enum_cls):
        return value
    return enum_cls(value)

def normalize_text(value: str | None) -> str:
    return " ".join((value or "").strip().upper().split())

def clean_text(value: str | None, field: str, max_length: int, *, required: bool = False, upper: bool = False, lower: bool = False) -> str | None:
    if value is None:
        if required:
            raise HTTPException(status_code=422, detail=f"{field} requerido")
        return None
    text = " ".join(str(value).strip().split())
    if not text:
        if required:
            raise HTTPException(status_code=422, detail=f"{field} requerido")
        return None
    if any(ord(char) < 32 for char in text):
        raise HTTPException(status_code=422, detail=f"{field} contiene caracteres no validos")
    if len(text) > max_length:
        raise HTTPException(status_code=422, detail=f"{field} excede {max_length} caracteres")
    if upper:
        return text.upper()
    if lower:
        return text.lower()
    return text

def clean_multiline_text(value: str | None, field: str, max_length: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if any(ord(char) < 32 and char not in "\r\n\t" for char in text):
        raise HTTPException(status_code=422, detail=f"{field} contiene caracteres no validos")
    if len(text) > max_length:
        raise HTTPException(status_code=422, detail=f"{field} excede {max_length} caracteres")
    return text

def clean_phone(value: str | None) -> str | None:
    phone = clean_text(value, "telefono", 30)
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if not PHONE_ALLOWED_RE.fullmatch(phone) or len(digits) < 7 or len(digits) > 15:
        raise HTTPException(status_code=422, detail="telefono solo acepta digitos y separadores (+, espacio, guion, parentesis); debe tener de 7 a 15 digitos")
    return phone

def clean_email(value: str | None) -> str | None:
    email = clean_text(value, "email", 160, lower=True)
    if email and not EMAIL_BASIC_RE.fullmatch(email):
        raise HTTPException(status_code=422, detail="email no valido")
    return email

def normalize_inventory_code(value: str) -> str:
    compact = " ".join(value.strip().replace("X", "x").split())
    if len(compact) >= 3 and compact[0] == "e" and compact[1] == "-" and compact[2:].isdigit():
        return compact
    return compact.upper().replace("X", "x")

def new_qr_token() -> str:
    return uuid.uuid4().hex

def next_folio(db: Session, prefix: str, model, column_name: str = "folio") -> str:
    year = datetime.now(LOCAL_TZ).year
    key = f"folio:{year}:{prefix}:{model.__tablename__}:{column_name}"
    counter = db.scalar(select(m.FolioCounter).where(m.FolioCounter.key == key).with_for_update())
    if counter is None:
        like = f"{year}-{prefix}-%"
        col = getattr(model, column_name)
        existing = db.scalars(select(col).where(col.like(like))).all()
        maximum = max((int(value.rsplit("-", 1)[-1]) for value in existing if value and value.rsplit("-", 1)[-1].isdigit()), default=0)
        counter = m.FolioCounter(key=key, value=maximum)
        db.add(counter)
        db.flush()
    counter.value += 1
    db.flush()
    return f"{year}-{prefix}-{counter.value:06d}"

def create_audit(db: Session, actor_id: str | None, entidad: str, entidad_id: str, accion: str, before=None, after=None, reason: str | None = None):
    db.add(
        m.AuditLog(
            actor_id=actor_id,
            entidad=entidad,
            entidad_id=entidad_id,
            accion=accion,
            before_data=stable_json(before) if before is not None else None,
            after_data=stable_json(after) if after is not None else None,
            reason=reason,
        )
    )
