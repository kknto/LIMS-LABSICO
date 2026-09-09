"""ensayes: endpoints del modulo de reportes de ensaye por muestra."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from ..database import get_db
from ..services import (
    create_ensaye_report,
    get_ensaye_report,
    list_ensaye_reports,
    list_samples_without_report,
    serialize_ensaye_report,
)
from ..services.storage import storage_open
from .deps import PUBLIC_BASE_URL, actor, require_role

router = APIRouter()

MUTATION_ROLES = {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.tecnico_laboratorio}


def _load_muestra(db: Session, muestra_id: str) -> m.MuestraCampo:
    muestra = db.scalar(
        select(m.MuestraCampo)
        .options(
            selectinload(m.MuestraCampo.cliente),
            selectinload(m.MuestraCampo.obra),
            selectinload(m.MuestraCampo.remision),
            selectinload(m.MuestraCampo.mezcla),
            selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.tipo_molde),
        )
        .where(m.MuestraCampo.id == muestra_id)
    )
    if not muestra:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    return muestra


@router.get("/ensayes/reportes")
def reportes_list(db: Session = Depends(get_db)):
    return [serialize_ensaye_report(r) for r in list_ensaye_reports(db)]


@router.get("/ensayes/reportes/{report_id}/archivo")
def reporte_archivo(report_id: str, version: int | None = None, db: Session = Depends(get_db)):
    informe = db.get(m.Informe, report_id)
    if not informe:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    version_row = db.scalar(select(m.InformeVersion).where(m.InformeVersion.informe_id == report_id, m.InformeVersion.version == version)) if version else None
    data = storage_open(version_row.pdf_storage_key if version_row else informe.pdf_storage_key)
    if data is None:
        raise HTTPException(status_code=404, detail="El informe aun no ha sido emitido")
    filename = f"{informe.folio}-v{version_row.version if version_row else informe.version}.pdf"
    return Response(content=data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/ensayes/reportes/{report_id}")
def reporte_detail(report_id: str, db: Session = Depends(get_db)):
    informe = get_ensaye_report(db, report_id)
    if not informe:
        raise HTTPException(status_code=404, detail="Reporte no encontrado")
    return serialize_ensaye_report(informe)


@router.post("/ensayes/reportes")
def reportes_create(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, MUTATION_ROLES)
    muestra_id = payload.get("muestra_id")
    if not muestra_id:
        raise HTTPException(status_code=422, detail="Se requiere muestra_id")
    muestra = _load_muestra(db, muestra_id)
    informe = create_ensaye_report(db, muestra, user.id)
    db.commit()
    informe = get_ensaye_report(db, informe.id)
    return serialize_ensaye_report(informe)


@router.get("/ensayes/muestras-sin-reporte")
def muestras_sin_reporte(db: Session = Depends(get_db)):
    return list_samples_without_report(db, PUBLIC_BASE_URL)
