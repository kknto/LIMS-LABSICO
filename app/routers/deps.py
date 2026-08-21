import io
import os

import segno
from fastapi import Depends, Header, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from ..database import get_db
from ..services import as_enum, get_or_create_personal, stable_json
from ..services.auth import get_user_for_token

PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "http://127.0.0.1:8001"


def _dev_auth_headers_enabled() -> bool:
    return os.getenv("LIMS_DEV_AUTH_HEADERS", "").lower() in ("1", "true", "yes")


def sample_options():
    return (
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item),
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.tipo_molde),
        selectinload(m.MuestraCampo.cliente),
        selectinload(m.MuestraCampo.obra),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.cliente),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.obra),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.concretera),
        selectinload(m.MuestraCampo.laboratorista_campo),
        selectinload(m.MuestraCampo.residente_obra),
        selectinload(m.MuestraCampo.mezcla),
    )

def qr_svg_response(url: str) -> Response:
    buffer = io.BytesIO()
    segno.make(url).save(buffer, kind="svg", scale=5, xmldecl=False)
    return Response(content=buffer.getvalue(), media_type="image/svg+xml")

def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def actor(
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
    x_user_email: str | None = Header(default=None),
    x_role: str | None = Header(default=None),
):
    token = _bearer_token(authorization)
    if token:
        user = get_user_for_token(db, token)
        if not user:
            raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
        db.commit()
        return user
    if _dev_auth_headers_enabled():
        email = x_user_email or "admin@lims.local"
        role = as_enum(m.PersonalRol, x_role, m.PersonalRol.laboratorista_campo)
        user = db.scalar(select(m.Personal).where(m.Personal.email == email))
        if not user:
            user = m.Personal(nombre=email.split("@")[0], email=email, rol=role)
            db.add(user)
            db.commit()
            db.refresh(user)
        return user
    raise HTTPException(status_code=401, detail="Autenticación requerida")

def require_role(user: m.Personal, allowed: set[m.PersonalRol]):
    if user.rol not in allowed:
        raise HTTPException(status_code=403, detail="Rol sin permiso para esta accion")

def add_sync_result(
    db: Session,
    idempotency_key: str,
    device_id: str,
    op: dict,
    server_id: str | None,
    result: dict,
):
    db.add(
        m.SyncOperation(
            idempotency_key=idempotency_key,
            device_id=device_id,
            op_id=op["op_id"],
            entity=op.get("entity"),
            action=op.get("action"),
            local_id=op.get("local_id") or (op.get("data") or {}).get("local_id"),
            server_id=server_id,
            result_json=stable_json(result),
        )
    )
