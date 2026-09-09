"""Agregador de routers del API por dominio.

Cada dominio vive en app/routers/: catalogs, samples, inventory, specimen,
reports, imports y sync. Este módulo solo los ensambla bajo el prefijo /api.
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from . import models as m
from .database import get_db
from .routers import auth, catalogs, ensayes, evidence, imports, inventory, reports, samples, specimen, sync_v2
from .routers.deps import actor, require_role
from .services import parse_dt

router = APIRouter(prefix="/api")


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "service": "lims-concreto"}


@router.get("/auditoria")
def list_audit(
    limit: int = 100,
    entidad: str | None = None,
    accion: str | None = None,
    db: Session = Depends(get_db),
    user: m.Personal = Depends(actor),
):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    query = select(m.AuditLog).order_by(m.AuditLog.created_at.desc()).limit(min(limit, 500))
    if entidad:
        query = query.where(m.AuditLog.entidad == entidad)
    if accion:
        query = query.where(m.AuditLog.accion == accion)
    rows = db.scalars(query).all()
    emails = {person.id: person.email for person in db.scalars(select(m.Personal)).all()}
    return [
        {
            "id": row.id,
            "created_at": parse_dt(row.created_at).isoformat() if row.created_at else None,
            "entidad": row.entidad,
            "entidad_id": row.entidad_id,
            "accion": row.accion,
            "actor_id": row.actor_id,
            "actor_email": emails.get(row.actor_id),
            "reason": row.reason,
        }
        for row in rows
    ]


router.include_router(auth.router)
router.include_router(catalogs.router)
router.include_router(samples.router)
router.include_router(inventory.router)
router.include_router(specimen.router)
router.include_router(ensayes.router)
router.include_router(evidence.router)
router.include_router(reports.router)
router.include_router(imports.router)
router.include_router(sync_v2.router)
