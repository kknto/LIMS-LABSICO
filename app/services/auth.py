"""auth: hashing de contraseñas y sesiones por token.

Las contraseñas se almacenan como `pbkdf2_sha256$iteraciones$salt_hex$hash_hex`
(no se guardan en claro). Las sesiones usan un token aleatorio opaco; en BD solo
se guarda su sha256, de modo que un dump de la base no permite robar sesiones.
"""

import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .base import LOCAL_TZ

PBKDF2_ITERATIONS = 260_000
SESSION_TTL = timedelta(days=30)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("pbkdf2_sha256$"):
        return False
    try:
        _, iterations, salt_hex, digest_hex = stored.split("$")
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
        return secrets.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def set_password(db: Session, user: m.Personal, password: str, must_change: bool = False) -> None:
    if not password or len(password) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres")
    user.password_hash = hash_password(password)
    user.must_change_password = must_change


def create_session(db: Session, user: m.Personal, ip_address: str | None = None, user_agent: str | None = None) -> str:
    token = secrets.token_urlsafe(40)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    db.add(
        m.UserSession(
            personal_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(LOCAL_TZ) + SESSION_TTL,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )
    user.last_login_at = datetime.now(LOCAL_TZ)
    db.commit()
    return token


def get_user_for_token(db: Session, token: str | None) -> m.Personal | None:
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    session = db.scalar(
        select(m.UserSession).where(m.UserSession.token_hash == token_hash, m.UserSession.is_active.is_(True))
    )
    if not session:
        return None
    expires_at = session.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=LOCAL_TZ)
        if expires_at < datetime.now(LOCAL_TZ):
            return None
    user = db.get(m.Personal, session.personal_id)
    if not user or not user.is_active:
        return None
    session.last_used_at = datetime.now(LOCAL_TZ)
    db.flush()
    return user


def revoke_session(db: Session, token: str | None) -> None:
    if not token:
        return
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    session = db.scalar(select(m.UserSession).where(m.UserSession.token_hash == token_hash))
    if session:
        session.is_active = False
        db.commit()