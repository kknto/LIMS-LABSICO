"""reportes: funciones de reportes."""

import hashlib
import csv
import io
import json
import math
import os
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import unicodedata
from zoneinfo import ZoneInfo

import segno
from PIL import Image as PILImage, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from .base import LOCAL_TZ, REPORT_DIR, normalize_inventory_code, parse_date, parse_dt, sha256_data, stable_json
from .catalogos import serialize_remision, verify_url
from .inventario import inventory_alerts, serialize_inventory_item
from .muestras import _active_or_latest_assignment, _latest_specimen_movements, mark_ready_and_overdue, serialize_daily_break_specimen, serialize_sample, specimen_lifecycle
from .storage import storage_save

def daily_break_report(
    db: Session,
    fecha: str | date | None,
    include_vencidos: bool = True,
    include_ensayados: bool = False,
    public_base_url: str = "http://127.0.0.1:8001",
    fecha_fin: str | date | None = None,
) -> dict:
    report_date = parse_date(fecha)
    end_date = parse_date(fecha_fin) if fecha_fin else report_date
    if report_date is None:
        raise HTTPException(status_code=422, detail="fecha requerida")
    if end_date is None:
        end_date = report_date
    if end_date < report_date:
        raise HTTPException(status_code=422, detail="fecha_fin no puede ser anterior a fecha")
    start = datetime.combine(report_date, datetime.min.time(), tzinfo=LOCAL_TZ)
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=LOCAL_TZ)
    mark_ready_and_overdue(db)

    options = (
        selectinload(m.Especimen.tipo_molde),
        selectinload(m.Especimen.ubicacion_actual),
        selectinload(m.Especimen.resultado),
        selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item),
        selectinload(m.Especimen.muestra).selectinload(m.MuestraCampo.cliente),
        selectinload(m.Especimen.muestra).selectinload(m.MuestraCampo.obra),
        selectinload(m.Especimen.muestra).selectinload(m.MuestraCampo.remision),
        selectinload(m.Especimen.muestra).selectinload(m.MuestraCampo.mezcla),
    )
    terminal_states = [m.EspecimenEstado.archivado, m.EspecimenEstado.descartado, m.EspecimenEstado.anulado]
    if not include_ensayados:
        terminal_states.append(m.EspecimenEstado.ensayado)

    scheduled_query = (
        select(m.Especimen)
        .options(*options)
        .where(
            m.Especimen.fecha_ruptura_programada >= start,
            m.Especimen.fecha_ruptura_programada < end,
            m.Especimen.estado.not_in(terminal_states),
        )
    )
    scheduled = db.scalars(scheduled_query).all()

    overdue = []
    if include_vencidos:
        overdue_query = (
            select(m.Especimen)
            .options(*options)
            .where(
                m.Especimen.fecha_ruptura_limite.is_not(None),
                m.Especimen.fecha_ruptura_limite < start,
                m.Especimen.estado.not_in([m.EspecimenEstado.ensayado, m.EspecimenEstado.archivado, m.EspecimenEstado.descartado, m.EspecimenEstado.anulado]),
            )
        )
        overdue = db.scalars(overdue_query).all()

    rows = [serialize_daily_break_specimen(specimen, "vencido", public_base_url) for specimen in overdue]
    rows.extend(serialize_daily_break_specimen(specimen, "programado", public_base_url) for specimen in scheduled)
    rows.sort(
        key=lambda item: (
            0 if item["grupo"] == "vencido" else 1,
            item["fecha_ruptura_programada"] or "",
            item["cliente"]["razon_social"] or "",
            item["obra"]["nombre"] or "",
            item["codigo_especimen"] or "",
        )
    )

    totals = {
        "total": len(rows),
        "programados": len(scheduled),
        "vencidos": len(overdue),
        "por_estado": {},
        "por_edad": {},
        "por_tipo_molde": {},
    }
    for item in rows:
        totals["por_estado"][item["estado"]] = totals["por_estado"].get(item["estado"], 0) + 1
        edad_key = str(item["edad_programada_dias"])
        totals["por_edad"][edad_key] = totals["por_edad"].get(edad_key, 0) + 1
        tipo_key = item["tipo_molde_codigo"] or "sin_tipo"
        totals["por_tipo_molde"][tipo_key] = totals["por_tipo_molde"].get(tipo_key, 0) + 1

    return {
        "fecha": report_date.isoformat(),
        "fecha_inicio": report_date.isoformat(),
        "fecha_fin": end_date.isoformat(),
        "timezone": str(LOCAL_TZ),
        "include_vencidos": include_vencidos,
        "include_ensayados": include_ensayados,
        "totales": totals,
        "especimenes": rows,
    }

def serialize_trace_specimen(specimen: m.Especimen, public_base_url: str = "http://127.0.0.1:8001", movimientos: list[dict] | None = None) -> dict:
    muestra = specimen.muestra
    remision = muestra.remision if muestra else None
    molde = _active_or_latest_assignment(specimen)
    resultado = specimen.resultado
    return {
        "id": specimen.id,
        "tipo": "especimen",
        "codigo": specimen.codigo_especimen or specimen.codigo_fisico,
        "codigo_especimen": specimen.codigo_especimen,
        "codigo_fisico": specimen.codigo_fisico,
        "qr_token": specimen.qr_token,
        "verify_url": verify_url("especimen", specimen.qr_token, public_base_url) if specimen.qr_token else None,
        "estado": specimen.estado.value,
        "lifecycle": specimen_lifecycle(specimen.estado),
        "edad_programada_dias": specimen.edad_programada_dias,
        "fecha_ruptura_programada": parse_dt(specimen.fecha_ruptura_programada).isoformat() if specimen.fecha_ruptura_programada else None,
        "fecha_ruptura_limite": parse_dt(specimen.fecha_ruptura_limite).isoformat() if specimen.fecha_ruptura_limite else None,
        "tipo_molde_codigo": specimen.tipo_molde.codigo if specimen.tipo_molde else None,
        "molde_fisico": serialize_inventory_item(molde) if molde else None,
        "ubicacion": {
            "id": specimen.ubicacion_actual.id,
            "codigo": specimen.ubicacion_actual.codigo,
            "descripcion": specimen.ubicacion_actual.descripcion,
        }
        if specimen.ubicacion_actual
        else None,
        "muestra": {
            "id": muestra.id,
            "folio": muestra.folio,
            "codigo_muestra": muestra.codigo_muestra,
            "elemento": muestra.elemento,
            "estado": muestra.estado.value,
            "fecha_muestreo": parse_dt(muestra.fecha_muestreo).isoformat() if muestra.fecha_muestreo else None,
        }
        if muestra
        else None,
        "remision": {
            "id": remision.id,
            "folio_interno": remision.folio_interno,
            "numero_remision": remision.numero_remision,
            "verify_url": verify_url("remision", remision.qr_token, public_base_url) if remision.qr_token else None,
        }
        if remision
        else None,
        "cliente": {"id": muestra.cliente_id, "razon_social": muestra.cliente.razon_social} if muestra and muestra.cliente else None,
        "obra": {"id": muestra.obra_id, "nombre": muestra.obra.nombre} if muestra and muestra.obra else None,
        "resultado": {
            "id": resultado.id,
            "estado": resultado.estado.value,
            "fecha_ensaye": parse_dt(resultado.fecha_ensaye).isoformat() if resultado.fecha_ensaye else None,
            "resistencia_kg_cm2": float(resultado.resistencia_kg_cm2) if resultado.resistencia_kg_cm2 is not None else None,
            "modulo_ruptura_kg_cm2": float(resultado.modulo_ruptura_kg_cm2) if resultado.modulo_ruptura_kg_cm2 is not None else None,
        }
        if resultado
        else None,
        "movimientos": movimientos or [],
    }

def remision_traceability(db: Session, remision: m.Remision, public_base_url: str = "http://127.0.0.1:8001") -> dict:
    sample_rows = sorted(remision.muestras, key=lambda row: row.codigo_muestra or row.folio or "")
    specimen_ids = [specimen.id for sample in sample_rows for specimen in sample.especimenes]
    movements = _latest_specimen_movements(db, specimen_ids)
    samples = []
    for sample in sample_rows:
        samples.append(
            {
                **serialize_sample(sample, public_base_url),
                "especimenes_trazabilidad": [
                    serialize_trace_specimen(specimen, public_base_url, movements.get(specimen.id, [])[:8])
                    for specimen in sorted(sample.especimenes, key=lambda row: row.numero_consecutivo)
                ],
            }
        )
    return {
        **serialize_remision(remision, include_muestras=False, public_base_url=public_base_url),
        "muestras": samples,
        "totales": {
            "muestras": len(samples),
            "especimenes": len(specimen_ids),
            "por_estado": {
                state.value: sum(1 for sample in sample_rows for specimen in sample.especimenes if specimen.estado == state)
                for state in m.EspecimenEstado
            },
        },
    }

def traceability_search(db: Session, query: str, public_base_url: str = "http://127.0.0.1:8001") -> dict:
    value = (query or "").strip()
    if len(value) < 2:
        raise HTTPException(status_code=422, detail="Capture al menos 2 caracteres para buscar")
    like = f"%{value}%"
    normalized = normalize_inventory_code(value)
    specimen_options = (
        selectinload(m.Especimen.tipo_molde),
        selectinload(m.Especimen.ubicacion_actual),
        selectinload(m.Especimen.resultado),
        selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item).selectinload(m.InventarioItem.tipo_molde),
        selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item).selectinload(m.InventarioItem.ubicacion_actual),
        selectinload(m.Especimen.muestra).options(*sample_options_for_trace()),
    )
    specimen = db.scalar(
        select(m.Especimen)
        .options(*specimen_options)
        .where(
            or_(
                m.Especimen.id == value,
                m.Especimen.codigo_especimen == value,
                m.Especimen.codigo_fisico == value,
                m.Especimen.qr_token == value,
            )
        )
        .order_by(m.Especimen.created_at.desc())
    )
    if specimen:
        movements = _latest_specimen_movements(db, [specimen.id]).get(specimen.id, [])[:8]
        return {
            "tipo": "especimen",
            "resumen": serialize_trace_specimen(specimen, public_base_url, movements),
            "acciones_disponibles": ["abrir_qr", "imprimir_etiqueta", "ver_remision", "recibir", "mover", "liberar_molde"],
        }

    sample = db.scalar(select(m.MuestraCampo).options(*sample_options_full_trace()).where(or_(m.MuestraCampo.id == value, m.MuestraCampo.codigo_muestra == value, m.MuestraCampo.folio == value, m.MuestraCampo.qr_token == value)).order_by(m.MuestraCampo.created_at.desc()))
    if sample:
        return {
            "tipo": "muestra",
            "resumen": serialize_sample(sample, public_base_url),
            "acciones_disponibles": ["abrir_qr", "imprimir_etiquetas", "ver_remision"],
        }

    remision = db.scalar(
        select(m.Remision)
        .options(
            selectinload(m.Remision.cliente),
            selectinload(m.Remision.obra),
            selectinload(m.Remision.concretera),
            selectinload(m.Remision.muestras).options(*sample_options_full_trace()),
        )
        .where(or_(m.Remision.id == value, m.Remision.folio_interno.ilike(like), m.Remision.numero_remision.ilike(like), m.Remision.qr_token == value))
        .order_by(m.Remision.created_at.desc())
    )
    if remision:
        return {
            "tipo": "remision",
            "resumen": remision_traceability(db, remision, public_base_url),
            "acciones_disponibles": ["abrir_qr", "ver_expediente"],
        }

    specimen = db.scalar(
        select(m.Especimen)
        .options(*specimen_options)
        .where(or_(m.Especimen.codigo_especimen.ilike(like), m.Especimen.codigo_fisico.ilike(like)))
        .order_by(m.Especimen.created_at.desc())
    )
    if specimen:
        movements = _latest_specimen_movements(db, [specimen.id]).get(specimen.id, [])[:8]
        return {
            "tipo": "especimen",
            "resumen": serialize_trace_specimen(specimen, public_base_url, movements),
            "acciones_disponibles": ["abrir_qr", "imprimir_etiqueta", "ver_remision", "recibir", "mover", "liberar_molde"],
        }

    sample = db.scalar(select(m.MuestraCampo).options(*sample_options_full_trace()).where(or_(m.MuestraCampo.codigo_muestra.ilike(like), m.MuestraCampo.folio.ilike(like))).order_by(m.MuestraCampo.created_at.desc()))
    if sample:
        return {
            "tipo": "muestra",
            "resumen": serialize_sample(sample, public_base_url),
            "acciones_disponibles": ["abrir_qr", "imprimir_etiquetas", "ver_remision"],
        }

    item = db.scalar(
        select(m.InventarioItem)
        .options(selectinload(m.InventarioItem.tipo_molde), selectinload(m.InventarioItem.ubicacion_actual), selectinload(m.InventarioItem.asignaciones).selectinload(m.AsignacionMoldeEspecimen.especimen).selectinload(m.Especimen.muestra))
        .where(or_(m.InventarioItem.id == value, m.InventarioItem.codigo.ilike(like), m.InventarioItem.codigo_normalizado == normalized))
        .order_by(m.InventarioItem.codigo)
    )
    if item:
        active_assignment = next((assignment for assignment in item.asignaciones if assignment.released_at is None), None)
        specimen_payload = None
        if active_assignment and active_assignment.especimen:
            specimen = db.scalar(select(m.Especimen).options(*specimen_options).where(m.Especimen.id == active_assignment.especimen_id))
            specimen_payload = serialize_trace_specimen(specimen, public_base_url) if specimen else None
        return {
            "tipo": "inventario",
            "resumen": {
                "item": serialize_inventory_item(item),
                "asignacion_activa": {
                    "id": active_assignment.id,
                    "assigned_at": parse_dt(active_assignment.assigned_at).isoformat() if active_assignment and active_assignment.assigned_at else None,
                    "especimen": specimen_payload,
                }
                if active_assignment
                else None,
            },
            "acciones_disponibles": ["ver_inventario", "liberar_molde"] if active_assignment else ["ver_inventario"],
        }

    raise HTTPException(status_code=404, detail="No se encontro trazabilidad para el codigo capturado")

def sample_options_for_trace():
    return (
        selectinload(m.MuestraCampo.cliente),
        selectinload(m.MuestraCampo.obra),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.cliente),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.obra),
        selectinload(m.MuestraCampo.laboratorista_campo),
        selectinload(m.MuestraCampo.mezcla),
    )

def sample_options_full_trace():
    return (
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item).selectinload(m.InventarioItem.tipo_molde),
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item).selectinload(m.InventarioItem.ubicacion_actual),
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.tipo_molde),
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.ubicacion_actual),
        selectinload(m.MuestraCampo.especimenes).selectinload(m.Especimen.resultado),
        selectinload(m.MuestraCampo.cliente),
        selectinload(m.MuestraCampo.obra),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.cliente),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.obra),
        selectinload(m.MuestraCampo.remision).selectinload(m.Remision.concretera),
        selectinload(m.MuestraCampo.laboratorista_campo),
        selectinload(m.MuestraCampo.residente_obra),
        selectinload(m.MuestraCampo.mezcla),
    )

def operation_summary(db: Session, fecha: str | date | None, public_base_url: str = "http://127.0.0.1:8001") -> dict:
    report_date = parse_date(fecha) or datetime.now(LOCAL_TZ).date()
    start = datetime.combine(report_date, datetime.min.time(), tzinfo=LOCAL_TZ)
    end = datetime.combine(report_date + timedelta(days=1), datetime.min.time(), tzinfo=LOCAL_TZ)
    mark_ready_and_overdue(db)
    daily = daily_break_report(db, report_date, include_vencidos=True, include_ensayados=False, public_base_url=public_base_url)
    muestras_hoy = db.scalar(select(func.count()).select_from(m.MuestraCampo).where(m.MuestraCampo.fecha_muestreo >= start, m.MuestraCampo.fecha_muestreo < end)) or 0
    por_recibir = db.scalar(
        select(func.count()).select_from(m.Especimen).where(m.Especimen.estado.in_([m.EspecimenEstado.creado_campo, m.EspecimenEstado.en_transito]))
    ) or 0
    inventario_alert_count = len(inventory_alerts(db, report_date))
    alertas_abiertas = db.scalar(select(func.count()).select_from(m.Alerta).where(m.Alerta.estado == m.AlertaEstado.abierta)) or 0
    return {
        "fecha": report_date.isoformat(),
        "muestras_hoy": muestras_hoy,
        "especimenes_por_recibir": por_recibir,
        "especimenes_a_ensayar": daily["totales"]["programados"],
        "especimenes_vencidos": daily["totales"]["vencidos"],
        "inventario_critico": inventario_alert_count,
        "alertas_abiertas": alertas_abiertas,
        "daily_break": daily,
    }

def _lab_defaults() -> dict:
    return {
        "nombre": os.getenv("LAB_NOMBRE", "Laboratorio de Concreto y Control de Calidad"),
        "lema": os.getenv("LAB_LEMA", "Soporte Técnico Especializado"),
        "web": os.getenv("LAB_WEB", "Visita nuestra página Web"),
        "emisor": os.getenv("LAB_EMISOR", "Ing. Civil. Israel Canto Sansores"),
        "emisor_cedula": os.getenv("LAB_EMISOR_CEDULA", "Céd. Prof. 02142855"),
        "emisor_aci": os.getenv("LAB_EMISOR_ACI", "ID American Concrete Institute"),
        "coordinador": os.getenv("LAB_COORDINADOR", "Arq. Carlos Perez Ortiz"),
        "coordinador_rol": os.getenv("LAB_COORDINADOR_ROL", "Coordinación de Operaciones"),
    }

_REPORT_BLUE = colors.HexColor("#12334e")
_REPORT_BLUE_LIGHT = colors.HexColor("#1f4e79")
_REPORT_GRAY = colors.HexColor("#444444")
_REPORT_ROW = colors.HexColor("#f2f5f8")

_STYLE_TITLE = ParagraphStyle("rtitle", fontName="Helvetica-Bold", fontSize=14, leading=17, textColor=_REPORT_BLUE)
_STYLE_SUB = ParagraphStyle("rsub", fontName="Helvetica", fontSize=9, leading=11.5, textColor=_REPORT_GRAY)
_STYLE_SMALL = ParagraphStyle("rsmall", fontName="Helvetica", fontSize=8, leading=10, textColor=colors.HexColor("#666666"))
_STYLE_LABEL = ParagraphStyle("rlabel", fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=colors.HexColor("#333333"))
_STYLE_VALUE = ParagraphStyle("rvalue", fontName="Helvetica", fontSize=8.5, leading=11, textColor=colors.HexColor("#111111"))
_STYLE_HEAD = ParagraphStyle("rhead", fontName="Helvetica-Bold", fontSize=8.5, leading=10, textColor=colors.white)
_STYLE_CELL = ParagraphStyle("rcell", fontName="Helvetica", fontSize=8.5, leading=10, textColor=colors.HexColor("#111111"))
_STYLE_CELLB = ParagraphStyle("rcellb", fontName="Helvetica-Bold", fontSize=8.5, leading=10, textColor=colors.HexColor("#111111"))


def _fmt(value, suffix="", decimals=2) -> str:
    if value is None:
        return "s/d"
    if isinstance(value, float) and math.isnan(value):
        return "s/d"
    if isinstance(value, float):
        text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    elif isinstance(value, int):
        text = str(value)
    else:
        text = str(value)
    return (text or "s/d") + suffix


def _d(value) -> str:
    dt = parse_dt(value)
    return dt.strftime("%d/%m/%Y") if dt else "s/d"


def _dt(value) -> str:
    dt = parse_dt(value)
    return dt.strftime("%d/%m/%Y %H:%M") if dt else "s/d"


def _hhmm(value) -> str:
    dt = parse_dt(value)
    return dt.strftime("%H:%M") if dt else "s/d"


def _qr_png_bytes(value: str, scale: int = 4, border: int = 4) -> bytes:
    qr = segno.make(value, error="m")
    matrix = qr.matrix
    size = len(matrix)
    dim = (size + 2 * border) * scale
    img = PILImage.new("RGB", (dim, dim), "white")
    draw = ImageDraw.Draw(img)
    for row in range(size):
        for col in range(size):
            if matrix[row][col]:
                x0 = (col + border) * scale
                y0 = (row + border) * scale
                draw.rectangle([x0, y0, x0 + scale - 1, y0 + scale - 1], fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _kv_row(label, value, value_style=_STYLE_VALUE) -> list:
    return [Paragraph(label, _STYLE_LABEL), Paragraph(_fmt(value) if value is not None else "s/d", value_style)]


def _section_row(title: str) -> Table:
    return Table(
        [[Paragraph(title, _STYLE_HEAD)]],
        colWidths=[720],
        style=TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _REPORT_BLUE_LIGHT),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        ),
    )


def _report_context(informe: m.Informe, sample: m.MuestraCampo, settings: dict | None = None) -> dict:
    cliente = sample.cliente
    obra = sample.obra
    remision = sample.remision
    mezcla = sample.mezcla
    tiempos = sample.tiempos
    laboratorista = sample.laboratorista_campo
    fc_diseno = (
        float(informe.fc_diseno_kg_cm2)
        if informe.fc_diseno_kg_cm2 is not None
        else (float(mezcla.resistencia_diseno_kg_cm2) if mezcla and mezcla.resistencia_diseno_kg_cm2 is not None else None)
    )
    specimens = []
    for e in sorted(sample.especimenes, key=lambda item: item.numero_consecutivo):
        r = e.resultado if e.resultado and e.resultado.estado == m.ResultadoEstado.aprobado else None
        resistencia = float(r.resistencia_kg_cm2) if r and r.resistencia_kg_cm2 is not None else None
        area = float(e.tipo_molde.area_cm2) if e.tipo_molde and e.tipo_molde.area_cm2 is not None else None
        pct = (resistencia / fc_diseno * 100) if (resistencia is not None and fc_diseno) else None
        specimens.append(
            {
                "codigo": e.codigo_especimen or e.codigo_fisico,
                "edad_programada": e.edad_programada_dias,
                "tipo_molde": e.tipo_molde.codigo if e.tipo_molde else None,
                "fecha_ensaye": _d(r.fecha_ensaye) if r and r.fecha_ensaye else None,
                "edad_real": float(r.edad_real_dias) if r and r.edad_real_dias is not None else None,
                "masa": float(r.masa_kg) if r and r.masa_kg is not None else None,
                "area": area,
                "carga": float(r.carga_maxima_kgf) if r and r.carga_maxima_kgf is not None else None,
                "resistencia": resistencia,
                "pct": pct,
                "falla": r.tipo_falla if r and r.tipo_falla else None,
                "estado": (r.estado.value if r else e.estado.value),
            }
        )
    return {
        "lab": {**_lab_defaults(), **(settings or {})},
        "folio": informe.folio,
        "version": informe.version,
        "emitido_at": _dt(informe.emitido_at),
        "fecha_colado": _d(informe.fecha_colado or sample.fecha_muestreo),
        "fc_diseno": fc_diseno,
        "edad_maxima": informe.edad_maxima_dias,
        "tipo_molde": informe.tipo_molde_codigo,
        "codigo_muestra": sample.codigo_muestra,
        "folio_muestra": sample.folio,
        "elemento": sample.elemento,
        "localizacion": sample.localizacion,
        "procedencia": sample.procedencia,
        "observaciones": sample.observaciones,
        "cliente": cliente.razon_social if cliente else None,
        "rfc": cliente.rfc if cliente else None,
        "obra": obra.nombre if obra else None,
        "obra_localizacion": obra.localizacion if obra else None,
        "procedencia_obra": obra.procedencia_default if obra else None,
        "laboratorista": laboratorista.nombre if laboratorista else None,
        "concretera": (
            (mezcla.concretera.nombre if mezcla and mezcla.concretera else None)
            or (remision.concretera.nombre if remision and remision.concretera else None)
        ),
        "cemento": mezcla.cemento if mezcla else None,
        "tma": float(mezcla.tma_mm) if mezcla and mezcla.tma_mm is not None else None,
        "revenimiento_nominal": float(mezcla.revenimiento_nominal_cm) if mezcla and mezcla.revenimiento_nominal_cm is not None else None,
        "revenimiento_tolerancia": float(mezcla.revenimiento_tolerancia_cm) if mezcla and mezcla.revenimiento_tolerancia_cm is not None else None,
        "revenimiento_obtenido": float(mezcla.revenimiento_obtenido_cm) if mezcla and mezcla.revenimiento_obtenido_cm is not None else None,
        "contenido_aire": float(mezcla.contenido_aire_pct) if mezcla and mezcla.contenido_aire_pct is not None else None,
        "temperatura_concreto": float(mezcla.temperatura_concreto_c) if mezcla and mezcla.temperatura_concreto_c is not None else None,
        "temperatura_ambiente": float(mezcla.temperatura_ambiente_c) if mezcla and mezcla.temperatura_ambiente_c is not None else None,
        "tipo_concreto": mezcla.tipo_concreto if mezcla else None,
        "remision_planta": mezcla.remision if mezcla else None,
        "remision_numero": remision.numero_remision if remision else None,
        "remision_folio": remision.folio_interno if remision else None,
        "remision_camion": remision.camion if remision else None,
        "remision_volumen": float(remision.volumen_m3) if remision and remision.volumen_m3 is not None else None,
        "salida": _hhmm(tiempos.salida_planta) if tiempos else None,
        "llegada": _hhmm(tiempos.llegada_obra) if tiempos else None,
        "inicio_descarga": _hhmm(tiempos.inicio_descarga) if tiempos else None,
        "fin_descarga": _hhmm(tiempos.fin_descarga) if tiempos else None,
        "specimens": specimens,
    }


def _report_flowables(ctx: dict, qr: Image | None, data_hash: str, verify_url_text: str | None) -> list:
    flowables = []
    lab = ctx["lab"]

    header = Table(
        [
            [Paragraph(f"<b>{lab['nombre']}</b>", _STYLE_TITLE), Paragraph(f"<b>{ctx['folio']}</b> · v{ctx['version']} · Emisión: {ctx['emitido_at']}", ParagraphStyle("rfolio", parent=_STYLE_SUB, alignment=2))],
            [Paragraph(lab["lema"], _STYLE_SUB), Paragraph("REPORTE DE ENSAYE DE CONCRETO ENDURECIDO", ParagraphStyle("rtitle2", parent=_STYLE_SUB, alignment=2, textColor=_REPORT_BLUE))],
            [Paragraph(lab["web"], _STYLE_SMALL), Paragraph(f"Muestra: {ctx['codigo_muestra'] or ctx['folio_muestra'] or 's/d'}", ParagraphStyle("rmuestra", parent=_STYLE_SMALL, alignment=2))],
        ],
        colWidths=[360, 360],
        style=TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ("LINEBELOW", (0, 2), (-1, 2), 1.2, _REPORT_BLUE),
            ]
        ),
    )
    flowables.append(header)
    flowables.append(Spacer(1, 4))

    flowables.append(_section_row("Identificación"))
    ident = Table(
        [
            _kv_row("Cliente:", ctx["cliente"], _STYLE_CELLB) + [Paragraph("Obra:", _STYLE_LABEL), Paragraph(ctx["obra"] or "s/d", _STYLE_CELL)],
            _kv_row("RFC:", ctx["rfc"]) + [Paragraph("Localización:", _STYLE_LABEL), Paragraph(ctx["obra_localizacion"] or ctx["localizacion"] or "s/d", _STYLE_CELL)],
            _kv_row("Procedencia:", ctx["procedencia"] or ctx["procedencia_obra"]) + [Paragraph("Elemento:", _STYLE_LABEL), Paragraph(ctx["elemento"] or "s/d", _STYLE_CELL)],
            _kv_row("Fecha de colado:", ctx["fecha_colado"]) + [Paragraph("Tipo de molde:", _STYLE_LABEL), Paragraph(ctx["tipo_molde"] or "s/d", _STYLE_CELL)],
        ],
        colWidths=[90, 270, 90, 270],
        style=_grid_style(),
    )
    flowables.append(ident)
    flowables.append(Spacer(1, 6))

    flowables.append(_section_row("Datos de proyecto y suministro"))
    revenimiento = []
    if ctx["revenimiento_nominal"] is not None or ctx["revenimiento_obtenido"] is not None:
        parts = []
        if ctx["revenimiento_nominal"] is not None:
            parts.append(f"nominal {_fmt(ctx['revenimiento_nominal'], ' cm')}")
        if ctx["revenimiento_obtenido"] is not None:
            parts.append(f"obtenido {_fmt(ctx['revenimiento_obtenido'], ' cm')}")
        if ctx["revenimiento_tolerancia"] is not None:
            parts.append(f"± {_fmt(ctx['revenimiento_tolerancia'], ' cm')}")
        revenimiento.append(" ".join(parts))
    supply = Table(
        [
            _kv_row("Concretera:", ctx["concretera"]) + [Paragraph("Cemento:", _STYLE_LABEL), Paragraph(_fmt(ctx["cemento"]), _STYLE_VALUE)],
            _kv_row("Camión:", ctx["remision_camion"]) + [Paragraph("TMA (mm):", _STYLE_LABEL), Paragraph(_fmt(ctx["tma"]), _STYLE_VALUE)],
            _kv_row("Volumen (m³):", ctx["remision_volumen"]) + [Paragraph("Revenimiento:", _STYLE_LABEL), Paragraph(" ".join(revenimiento) or "s/d", _STYLE_VALUE)],
            _kv_row("Temp. concreto (°C):", ctx["temperatura_concreto"]) + [Paragraph("Temp. ambiente (°C):", _STYLE_LABEL), Paragraph(_fmt(ctx["temperatura_ambiente"]), _STYLE_VALUE)],
            _kv_row("Tipo de concreto:", ctx["tipo_concreto"]) + [Paragraph("Aire (%):", _STYLE_LABEL), Paragraph(_fmt(ctx["contenido_aire"]), _STYLE_VALUE)],
            _kv_row("Remisión:", ctx["remision_numero"] or ctx["remision_folio"] or ctx["remision_planta"]) + [Paragraph("f'c de diseño:", _STYLE_LABEL), Paragraph(_fmt(ctx["fc_diseno"], " kg/cm²"), _STYLE_CELLB)],
            [Paragraph("Tiempos logística:", _STYLE_LABEL), Paragraph(f"Salida {ctx['salida']} · Llegada {ctx['llegada']} · Descarga {ctx['inicio_descarga']}–{ctx['fin_descarga']}", _STYLE_VALUE), Paragraph("Edad máxima:", _STYLE_LABEL), Paragraph(_fmt(ctx["edad_maxima"], " días"), _STYLE_VALUE)],
        ],
        colWidths=[90, 270, 90, 270],
        style=_grid_style(),
    )
    flowables.append(supply)
    flowables.append(Spacer(1, 6))

    flowables.append(_section_row("Resultados de ensaye a la compresión"))
    head_row = [Paragraph("Parámetro", _STYLE_HEAD)] + [Paragraph(f"Especimen {i + 1}", _STYLE_HEAD) for i in range(len(ctx["specimens"]))]
    data_rows = [head_row]
    labels = [
        ("Código", "codigo"),
        ("Edad programada (días)", "edad_programada"),
        ("Fecha de ensaye", "fecha_ensaye"),
        ("Edad real (días)", "edad_real"),
        ("Masa (kg)", "masa"),
        ("Área (cm²)", "area"),
        ("Carga máxima (kgf)", "carga"),
        ("Resistencia (kg/cm²)", "resistencia"),
        ("% vs f'c de diseño", "pct"),
        ("Tipo de falla", "falla"),
        ("Estado", "estado"),
    ]
    for label, field in labels:
        row = [Paragraph(label, _STYLE_CELLB)]
        for spec in ctx["specimens"]:
            value = spec[field]
            if isinstance(value, float):
                text = _fmt(value, decimals=3 if field in ("masa", "area", "edad_real") else 2)
            else:
                text = _fmt(value)
            row.append(Paragraph(text, _STYLE_CELL))
        data_rows.append(row)
    results = Table(data_rows, colWidths=[160] + [140] * len(ctx["specimens"]), style=_grid_style(header_rows=1))
    flowables.append(results)
    flowables.append(Spacer(1, 6))

    observaciones = ctx["observaciones"] or "Sin observaciones."
    nota = "Ensayes realizados conforme a NMX-C-083-ONNCCE (ASTM C39). Resultados de resistencia a la compresión en kg/cm²."
    obs = Table(
        [
            [Paragraph("Observaciones", _STYLE_CELLB), Paragraph(observaciones, _STYLE_VALUE)],
            [Paragraph("Nota", _STYLE_CELLB), Paragraph(nota, _STYLE_SMALL)],
        ],
        colWidths=[140, 580],
        style=_grid_style(),
    )
    flowables.append(obs)
    flowables.append(Spacer(1, 8))

    right_cell = []
    if qr is not None and verify_url_text:
        right_cell.append(qr)
        right_cell.append(Paragraph("Documento verificable en:", _STYLE_LABEL))
        right_cell.append(Paragraph(verify_url_text, _STYLE_SMALL))
    right_cell.append(Paragraph(f"Huella de datos SHA-256: {data_hash}", _STYLE_SMALL))
    right = Table([[cell] for cell in right_cell], colWidths=[270], style=TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))

    left_cell = [
        Paragraph("ELABORÓ", ParagraphStyle("rlab", parent=_STYLE_SMALL, textColor=_REPORT_BLUE)),
        Paragraph(f"<b>{lab['emisor']}</b>", _STYLE_VALUE),
        Paragraph(f"{lab['lema']} · {lab['emisor_cedula']}", _STYLE_SMALL),
        Paragraph(lab["emisor_aci"], _STYLE_SMALL),
        Spacer(1, 8),
        Paragraph("COORDINACIÓN", ParagraphStyle("rcoord", parent=_STYLE_SMALL, textColor=_REPORT_BLUE)),
        Paragraph(f"<b>{lab['coordinador']}</b>", _STYLE_VALUE),
        Paragraph(lab["coordinador_rol"], _STYLE_SMALL),
    ]
    left = Table([[cell] for cell in left_cell], colWidths=[450], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    footer = Table(
        [[left, right]],
        colWidths=[450, 270],
        style=TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1.2, _REPORT_BLUE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        ),
    )
    flowables.append(footer)
    return flowables


def _grid_style(header_rows: int = 0) -> TableStyle:
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbbbbb")),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    if header_rows:
        style.append(("BACKGROUND", (0, 0), (-1, header_rows - 1), _REPORT_BLUE_LIGHT))
    return TableStyle(style)


def _page_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawCentredString(doc.pagesize[0] / 2, 8 * mm, f"{doc.title} · Página {doc.page}")
    canvas.restoreState()


def emit_report_file(informe: m.Informe, sample: m.MuestraCampo, public_base_url: str = "http://127.0.0.1:8001", settings: dict | None = None) -> tuple[str, str]:
    """Genera el informe de ensaye en PDF y devuelve (storage_key, sha256)."""
    ctx = _report_context(informe, sample, settings)
    data_hash = sha256_data(stable_json(ctx))
    verify_url_text = None
    qr = None
    if informe.qr_token:
        verify_url_text = f"{public_base_url.rstrip('/')}/v/{informe.qr_token}"
        qr = Image(io.BytesIO(_qr_png_bytes(verify_url_text)), width=26 * mm, height=26 * mm)
    flowables = _report_flowables(ctx, qr, data_hash, verify_url_text)
    key = f"informes/{informe.folio}/v{informe.version}.pdf"
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
        title=f"Informe {informe.folio}",
        author=ctx["lab"]["nombre"],
    )
    doc.build(flowables, onFirstPage=_page_footer, onLaterPages=_page_footer)
    pdf_bytes = buffer.getvalue()
    storage_key = storage_save(key, pdf_bytes, content_type="application/pdf")
    return storage_key, hashlib.sha256(pdf_bytes).hexdigest()
