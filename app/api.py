"""Agregador de routers del API por dominio.

Cada dominio vive en app/routers/: catalogs, samples, inventory, specimen,
reports, imports y sync. Este módulo solo los ensambla bajo el prefijo /api.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .database import get_db
from .routers import catalogs, ensayes, imports, inventory, reports, samples, specimen, sync

router = APIRouter(prefix="/api")


@router.get("/health")
def health(db: Session = Depends(get_db)):
    return {"status": "ok", "service": "lims-concreto"}


router.include_router(catalogs.router)
router.include_router(samples.router)
router.include_router(inventory.router)
router.include_router(specimen.router)
router.include_router(ensayes.router)
router.include_router(reports.router)
router.include_router(imports.router)
router.include_router(sync.router)