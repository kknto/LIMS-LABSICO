"""Reportes de ensaye por muestra: creacion idempotente, serializacion y consulta."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from .base import create_audit, next_folio, parse_dt
from .muestras import serialize_sample


def ensaye_report_options():
    return (
        selectinload(m.Informe.versiones),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.cliente),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.obra),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.remision),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.mezcla),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.tipo_molde),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.resultado),
        selectinload(m.Informe.muestra).selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item),
    )


def get_ensaye_report(db: Session, report_id: str) -> m.Informe | None:
    return db.scalar(select(m.Informe).options(*ensaye_report_options()).where(m.Informe.id == report_id))


def list_ensaye_reports(db: Session, limit: int = 100) -> list[m.Informe]:
    return list(
        db.scalars(
            select(m.Informe)
            .options(*ensaye_report_options())
            .where(m.Informe.estado != m.InformeEstado.anulado)
            .order_by(m.Informe.created_at.desc())
            .limit(limit)
        ).all()
    )


def create_ensaye_report(db: Session, muestra: m.MuestraCampo, actor_id: str | None = None) -> m.Informe:
    existing = db.scalar(
        select(m.Informe)
        .where(m.Informe.muestra_id == muestra.id, m.Informe.estado != m.InformeEstado.anulado)
        .order_by(m.Informe.created_at.desc())
    )
    if existing:
        return existing

    specimens = sorted(muestra.especimenes, key=lambda e: e.numero_consecutivo)
    edad_maxima = max((e.edad_programada_dias for e in specimens), default=28)
    tipo_molde_codigo = next((e.tipo_molde.codigo for e in specimens if e.tipo_molde), None) or "E-15x30"

    informe = m.Informe(
        folio=next_folio(db, "INF", m.Informe),
        cliente_id=muestra.cliente_id,
        obra_id=muestra.obra_id,
        muestra_id=muestra.id,
        fecha_colado=muestra.fecha_muestreo,
        fc_diseno_kg_cm2=muestra.mezcla.resistencia_diseno_kg_cm2 if muestra.mezcla else None,
        edad_maxima_dias=edad_maxima,
        tipo_molde_codigo=tipo_molde_codigo,
    )
    db.add(informe)
    db.flush()
    create_audit(db, actor_id, "informes", informe.id, "crear", after={"muestra_id": muestra.id})
    return informe


def serialize_ensaye_report(informe: m.Informe) -> dict:
    muestra = informe.muestra
    specimens = sorted((e for e in (muestra.especimenes if muestra else [])), key=lambda e: e.numero_consecutivo)
    ensayados = sum(1 for e in specimens if e.resultado)
    aprobados = sum(1 for e in specimens if e.resultado and e.resultado.estado == m.ResultadoEstado.aprobado)

    molde_fisico: dict[str, str] = {}
    for e in specimens:
        for a in e.asignaciones_molde:
            if a.released_at is None and a.inventario_item:
                molde_fisico[e.id] = a.inventario_item.codigo
                break

    remision = muestra.remision if muestra else None

    def iso(value) -> str | None:
        return parse_dt(value).isoformat() if value else None

    return {
        "id": informe.id,
        "folio": informe.folio,
        "estado": informe.estado.value,
        "verify_url": f"/api/public/verify/{informe.qr_token}" if informe.qr_token else None,
        "public_url": f"/v/{informe.qr_token}" if informe.qr_token else None,
        "file_url": f"/api/ensayes/reportes/{informe.id}/archivo" if informe.pdf_storage_key else None,
        "tipo_emision": (informe.versiones[-1].tipo if informe.versiones else None),
        "versiones": [
            {"version": v.version, "tipo": v.tipo, "estado": v.estado, "pdf_sha256": v.pdf_sha256, "file_url": f"/api/ensayes/reportes/{informe.id}/archivo?version={v.version}", "verify_url": f"/api/public/verify/{v.qr_token}", "public_url": f"/v/{v.qr_token}"}
            for v in informe.versiones
        ],
        "fecha_colado": iso(informe.fecha_colado),
        "fc_diseno_kg_cm2": float(informe.fc_diseno_kg_cm2) if informe.fc_diseno_kg_cm2 is not None else None,
        "edad_maxima_dias": informe.edad_maxima_dias,
        "tipo_molde_codigo": informe.tipo_molde_codigo,
        "created_at": iso(informe.created_at),
        "avance": {"total": len(specimens), "ensayados": ensayados, "aprobados": aprobados},
        "muestra": (
            {
                "id": muestra.id,
                "folio": muestra.folio,
                "codigo_muestra": muestra.codigo_muestra,
                "elemento": muestra.elemento,
                "fecha_muestreo": iso(muestra.fecha_muestreo),
            }
            if muestra
            else None
        ),
        "cliente": (
            {"id": muestra.cliente_id, "razon_social": muestra.cliente.razon_social}
            if muestra and muestra.cliente
            else None
        ),
        "obra": (
            {"id": muestra.obra_id, "nombre": muestra.obra.nombre} if muestra and muestra.obra else None
        ),
        "remision": (
            {
                "id": remision.id,
                "folio_interno": remision.folio_interno,
                "numero_remision": remision.numero_remision,
            }
            if remision
            else None
        ),
        "especimenes": [
            {
                "id": e.id,
                "numero_consecutivo": e.numero_consecutivo,
                "codigo_especimen": e.codigo_especimen,
                "codigo_fisico": e.codigo_fisico,
                "estado": e.estado.value,
                "edad_programada_dias": e.edad_programada_dias,
                "tipo_molde_codigo": e.tipo_molde.codigo if e.tipo_molde else None,
                "molde_fisico_codigo": molde_fisico.get(e.id),
                "fecha_ruptura_programada": iso(e.fecha_ruptura_programada),
                "fecha_ruptura_limite": iso(e.fecha_ruptura_limite),
                "resultado": (
                    {
                        "id": e.resultado.id,
                        "revision": e.resultado.revision,
                        "estado": e.resultado.estado.value,
                        "fecha_ensaye": iso(e.resultado.fecha_ensaye),
                        "masa_kg": float(e.resultado.masa_kg) if e.resultado.masa_kg is not None else None,
                        "carga_maxima_kgf": (
                            float(e.resultado.carga_maxima_kgf) if e.resultado.carga_maxima_kgf is not None else None
                        ),
                        "resistencia_kg_cm2": (
                            float(e.resultado.resistencia_kg_cm2)
                            if e.resultado.resistencia_kg_cm2 is not None
                            else None
                        ),
                        "edad_real_dias": (
                            float(e.resultado.edad_real_dias) if e.resultado.edad_real_dias is not None else None
                        ),
                        "tipo_falla": e.resultado.tipo_falla,
                        "observaciones": e.resultado.observaciones,
                        "firmado_at": iso(e.resultado.firmado_at),
                    }
                    if e.resultado
                    else None
                ),
            }
            for e in specimens
        ],
    }


def list_samples_without_report(db: Session, public_base_url: str = "http://127.0.0.1:8001") -> list[dict]:
    has_report = (
        select(m.Informe.id).where(m.Informe.muestra_id == m.MuestraCampo.id, m.Informe.estado != m.InformeEstado.anulado)
    ).exists()
    muestras = db.scalars(
        select(m.MuestraCampo)
        .options(
            selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item),
            selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.tipo_molde),
            selectinload(m.MuestraCampo.cliente),
            selectinload(m.MuestraCampo.obra),
            selectinload(m.MuestraCampo.remision),
            selectinload(m.MuestraCampo.laboratorista_campo),
            selectinload(m.MuestraCampo.residente_obra),
            selectinload(m.MuestraCampo.mezcla),
        )
        .where(~has_report)
        .order_by(m.MuestraCampo.fecha_muestreo.desc())
        .limit(200)
    ).all()
    return [serialize_sample(s, public_base_url) for s in muestras]
