"""configuracion: identidad del laboratorio (nombre, emisor, firmas, contacto).

Fila única (`id = "lab"`) que sobreescribe los defaults por env `LAB_*` usados en
la emisión de informes. Se expone en `/api/settings` (lectura) y solo el
administrador puede editarla.
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models as m
from .base import clean_email, clean_text, create_audit

_FIELDS = (
    ("nombre", 220),
    ("lema", 220),
    ("web", 240),
    ("emisor", 180),
    ("emisor_cedula", 120),
    ("emisor_aci", 180),
    ("coordinador", 180),
    ("coordinador_rol", 180),
    ("direccion", 1000),
    ("telefono", 40),
    ("email", 160),
)


def get_lab_settings(db: Session) -> m.ConfiguracionLab:
    row = db.get(m.ConfiguracionLab, "lab")
    if not row:
        row = m.ConfiguracionLab(id="lab")
        db.add(row)
        db.flush()
    return row


def serialize_lab_settings(row: m.ConfiguracionLab) -> dict:
    return {field: getattr(row, field) for field, _ in _FIELDS}


def update_lab_settings(db: Session, payload: dict, actor_id: str | None = None) -> m.ConfiguracionLab:
    row = get_lab_settings(db)
    before = serialize_lab_settings(row)
    for field, max_length in _FIELDS:
        if field not in payload:
            continue
        value = payload[field]
        if field == "email":
            cleaned = clean_email(value)
        else:
            cleaned = clean_text(value, field, max_length) if value else None
        setattr(row, field, cleaned)
    create_audit(db, actor_id, "configuracion_lab", "lab", "editar", before=before, after=serialize_lab_settings(row))
    return row