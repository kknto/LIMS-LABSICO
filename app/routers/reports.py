"""reports: endpoints del dominio reports."""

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
from .deps import PUBLIC_BASE_URL, actor, qr_svg_response, require_role, sample_options
from ..services import LOCAL_TZ, create_audit, daily_break_report, emit_report_file, next_folio, operation_summary, parse_dt, remision_traceability, serialize_remision, serialize_sample, traceability_search
from ..services.configuracion import get_lab_settings, serialize_lab_settings, update_lab_settings

router = APIRouter()

@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return serialize_lab_settings(get_lab_settings(db))

@router.patch("/settings")
def patch_settings(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador})
    row = update_lab_settings(db, payload, user.id)
    db.commit()
    db.refresh(row)
    return serialize_lab_settings(row)

@router.get("/remisiones/{remision_id}/trazabilidad")
def get_remision_trace(remision_id: str, db: Session = Depends(get_db)):
    remision = db.scalar(
        select(m.Remision)
        .options(
            selectinload(m.Remision.cliente),
            selectinload(m.Remision.obra),
            selectinload(m.Remision.concretera),
            selectinload(m.Remision.muestras).options(*sample_options()),
        )
        .where(m.Remision.id == remision_id)
    )
    if not remision:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    return remision_traceability(db, remision, PUBLIC_BASE_URL)

@router.get("/remisiones/{remision_id}/expediente")
def get_remision_expediente(remision_id: str, db: Session = Depends(get_db)):
    return get_remision_trace(remision_id, db)

@router.get("/reportes/rupturas-diarias")
def get_daily_break_report(
    fecha: date | None = None,
    fecha_inicio: date | None = None,
    fecha_fin: date | None = None,
    include_vencidos: bool = True,
    include_ensayados: bool = False,
    db: Session = Depends(get_db),
):
    start_date = fecha_inicio or fecha
    report = daily_break_report(db, start_date, include_vencidos=include_vencidos, include_ensayados=include_ensayados, public_base_url=PUBLIC_BASE_URL, fecha_fin=fecha_fin)
    db.commit()
    return report

@router.get("/operacion/resumen")
def get_operation_summary(fecha: date | None = None, db: Session = Depends(get_db)):
    summary = operation_summary(db, fecha, PUBLIC_BASE_URL)
    db.commit()
    return summary

@router.get("/trazabilidad/buscar")
def search_traceability(q: str, db: Session = Depends(get_db)):
    return traceability_search(db, q, PUBLIC_BASE_URL)

@router.post("/informes")
def create_report(payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio})
    sample = db.get(m.MuestraCampo, payload.get("muestra_id"))
    if not sample:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    informe = m.Informe(folio=next_folio(db, "INF", m.Informe), cliente_id=sample.cliente_id, obra_id=sample.obra_id, muestra_id=sample.id)
    db.add(informe)
    db.flush()
    create_audit(db, user.id, "informes", informe.id, "crear", after={"muestra_id": sample.id})
    db.commit()
    db.refresh(informe)
    return {"id": informe.id, "folio": informe.folio, "estado": informe.estado.value}

def _load_informe_for_emit(db: Session, report_id: str) -> m.Informe:
    informe = db.get(m.Informe, report_id)
    if not informe:
        raise HTTPException(status_code=404, detail="Informe no encontrado")
    return informe


def _emit_informe_pdf(db: Session, informe: m.Informe, user: m.Personal) -> None:
    sample = db.scalar(
        select(m.MuestraCampo)
        .options(
            selectinload(m.MuestraCampo.cliente),
            selectinload(m.MuestraCampo.obra),
            selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.tipo_molde),
            selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.resultado),
        )
        .where(m.MuestraCampo.id == informe.muestra_id)
    )
    informe.qr_token = informe.qr_token or uuid.uuid4().hex
    lab_settings = serialize_lab_settings(get_lab_settings(db))
    storage_key, pdf_hash = emit_report_file(informe, sample, PUBLIC_BASE_URL, settings=lab_settings)
    informe.pdf_storage_key = storage_key
    informe.pdf_sha256 = pdf_hash
    informe.emitido_por_id = user.id
    informe.emitido_at = datetime.now(LOCAL_TZ)


INFORME_ROLES = {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio}


@router.post("/informes/{report_id}/emitir")
def emit_report(report_id: str, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, INFORME_ROLES)
    informe = _load_informe_for_emit(db, report_id)
    _emit_informe_pdf(db, informe, user)
    informe.estado = m.InformeEstado.emitido
    create_audit(db, user.id, "informes", informe.id, "emitir", after={"pdf_sha256": informe.pdf_sha256, "qr_token": informe.qr_token})
    db.commit()
    return _serialize_informe_estado(informe)


@router.post("/informes/{report_id}/anular")
def anular_report(report_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, INFORME_ROLES)
    informe = _load_informe_for_emit(db, report_id)
    reason = (payload or {}).get("reason")
    if not reason:
        raise HTTPException(status_code=422, detail="La anulacion requiere reason")
    if informe.estado == m.InformeEstado.anulado:
        raise HTTPException(status_code=409, detail="El informe ya esta anulado")
    before = {"estado": informe.estado.value}
    informe.estado = m.InformeEstado.anulado
    create_audit(db, user.id, "informes", informe.id, "anular", before=before, after={"estado": informe.estado.value}, reason=reason)
    db.commit()
    return _serialize_informe_estado(informe)


@router.post("/informes/{report_id}/rectificar")
def rectificar_report(report_id: str, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor)):
    require_role(user, INFORME_ROLES)
    informe = _load_informe_for_emit(db, report_id)
    reason = (payload or {}).get("reason")
    if not reason:
        raise HTTPException(status_code=422, detail="La rectificacion requiere reason")
    if informe.estado == m.InformeEstado.borrador:
        raise HTTPException(status_code=409, detail="Un informe borrador aun no puede rectificarse; emitelo primero")
    before = {"estado": informe.estado.value, "version": informe.version, "pdf_sha256": informe.pdf_sha256}
    informe.version += 1
    _emit_informe_pdf(db, informe, user)
    informe.estado = m.InformeEstado.rectificado
    create_audit(
        db,
        user.id,
        "informes",
        informe.id,
        "rectificar",
        before=before,
        after={"estado": informe.estado.value, "version": informe.version, "pdf_sha256": informe.pdf_sha256},
        reason=reason,
    )
    db.commit()
    return _serialize_informe_estado(informe)


def _serialize_informe_estado(informe: m.Informe) -> dict:
    return {
        "id": informe.id,
        "folio": informe.folio,
        "estado": informe.estado.value,
        "version": informe.version,
        "pdf_sha256": informe.pdf_sha256,
        "verify_url": f"/api/public/verify/{informe.qr_token}" if informe.qr_token else None,
        "public_url": f"/v/{informe.qr_token}" if informe.qr_token else None,
    }


@router.get("/public/verify/{qr_token}")
def verify_report(qr_token: str, db: Session = Depends(get_db)):
    informe = db.scalar(select(m.Informe).where(m.Informe.qr_token == qr_token))
    if not informe:
        raise HTTPException(status_code=404, detail="Informe no encontrado")
    settings = serialize_lab_settings(get_lab_settings(db))
    return {
        "vigente": informe.estado in {m.InformeEstado.emitido, m.InformeEstado.rectificado},
        "folio": informe.folio,
        "estado": informe.estado.value,
        "version": informe.version,
        "pdf_sha256": informe.pdf_sha256,
        "emitido_at": parse_dt(informe.emitido_at).isoformat() if informe.emitido_at else None,
        "laboratorio": {
            key: settings.get(key)
            for key in (
                "nombre",
                "lema",
                "web",
                "emisor",
                "emisor_cedula",
                "emisor_aci",
                "coordinador",
                "coordinador_rol",
                "direccion",
                "telefono",
                "email",
            )
        },
    }

@router.get("/public/verify/remision/{qr_token}")
def verify_remision(qr_token: str, db: Session = Depends(get_db)):
    remision = db.scalar(
        select(m.Remision)
        .options(selectinload(m.Remision.cliente), selectinload(m.Remision.obra), selectinload(m.Remision.concretera), selectinload(m.Remision.muestras))
        .where(m.Remision.qr_token == qr_token)
    )
    if not remision:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    return serialize_remision(remision, include_muestras=False, public_base_url=PUBLIC_BASE_URL)

@router.get("/public/verify/muestra/{qr_token}")
def verify_muestra(qr_token: str, db: Session = Depends(get_db)):
    muestra = db.scalar(select(m.MuestraCampo).options(*sample_options()).where(m.MuestraCampo.qr_token == qr_token))
    if not muestra:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    return serialize_sample(muestra, PUBLIC_BASE_URL)

@router.get("/public/verify/especimen/{qr_token}")
def verify_especimen(qr_token: str, db: Session = Depends(get_db)):
    specimen = db.scalar(
        select(m.Especimen)
        .options(
            selectinload(m.Especimen.tipo_molde),
            selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item),
            selectinload(m.Especimen.muestra).options(*sample_options()),
        )
        .where(m.Especimen.qr_token == qr_token)
    )
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
    active_assignment = next((item for item in specimen.asignaciones_molde if item.released_at is None), None)
    return {
        "id": specimen.id,
        "codigo_especimen": specimen.codigo_especimen,
        "codigo_fisico": specimen.codigo_fisico,
        "estado": specimen.estado.value,
        "tipo_molde_codigo": specimen.tipo_molde.codigo if specimen.tipo_molde else None,
        "edad_programada_dias": specimen.edad_programada_dias,
        "fecha_ruptura_programada": parse_dt(specimen.fecha_ruptura_programada).isoformat(),
        "molde_fisico_codigo": active_assignment.inventario_item.codigo if active_assignment and active_assignment.inventario_item else None,
        "muestra": serialize_sample(specimen.muestra, PUBLIC_BASE_URL),
    }

@router.get("/qr/remision/{remision_id}.svg")
def remision_qr(remision_id: str, db: Session = Depends(get_db)):
    remision = db.get(m.Remision, remision_id)
    if not remision:
        raise HTTPException(status_code=404, detail="Remision no encontrada")
    return qr_svg_response(f"{PUBLIC_BASE_URL.rstrip('/')}/v/r/{remision.qr_token}")

@router.get("/qr/muestra/{sample_id}.svg")
def muestra_qr(sample_id: str, db: Session = Depends(get_db)):
    muestra = db.get(m.MuestraCampo, sample_id)
    if not muestra:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    if not muestra.qr_token:
        raise HTTPException(status_code=404, detail="Muestra sin QR generado")
    return qr_svg_response(f"{PUBLIC_BASE_URL.rstrip('/')}/v/m/{muestra.qr_token}")

@router.get("/qr/especimen/{specimen_id}.svg")
def especimen_qr(specimen_id: str, db: Session = Depends(get_db)):
    specimen = db.get(m.Especimen, specimen_id)
    if not specimen:
        raise HTTPException(status_code=404, detail="Especimen no encontrado")
    if not specimen.qr_token:
        raise HTTPException(status_code=404, detail="Especimen sin QR generado")
    return qr_svg_response(f"{PUBLIC_BASE_URL.rstrip('/')}/v/e/{specimen.qr_token}")
