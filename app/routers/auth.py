"""auth: autenticación por token (login, logout, sesión, cambio de contraseña)."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..database import get_db
from ..services import clean_email, create_audit
from ..services.auth import create_session, get_user_for_token, revoke_session, set_password, verify_password

router = APIRouter()


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def serialize_user(user: m.Personal) -> dict:
    return {
        "id": user.id,
        "nombre": user.nombre,
        "email": user.email,
        "rol": user.rol.value,
        "must_change_password": user.must_change_password,
    }


@router.post("/auth/login")
def login(payload: dict, request: Request, db: Session = Depends(get_db)):
    email = clean_email(payload.get("email"))
    password = payload.get("password") or ""
    if not email or not password:
        raise HTTPException(status_code=422, detail="email y contraseña requeridos")
    user = db.scalar(select(m.Personal).where(m.Personal.email == email))
    if not user or not user.is_active or not user.password_hash or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales inválidas")
    token = create_session(
        db,
        user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    create_audit(db, user.id, "personal", user.id, "login")
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}


@router.get("/auth/me")
def me(db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    user = get_user_for_token(db, _bearer_token(authorization))
    if not user:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
    return serialize_user(user)


@router.post("/auth/logout")
def logout(db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    revoke_session(db, _bearer_token(authorization))
    return {"logout": True}


@router.post("/auth/change-password")
def change_password(payload: dict, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    user = get_user_for_token(db, _bearer_token(authorization))
    if not user:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
    current_password = payload.get("current_password") or ""
    new_password = payload.get("new_password") or ""
    if not user.password_hash or not verify_password(current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="La contraseña actual es incorrecta")
    try:
        set_password(db, user, new_password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    user.must_change_password = False
    create_audit(db, user.id, "personal", user.id, "change_password")
    db.commit()
    return {"ok": True}