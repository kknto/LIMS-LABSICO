"""importaciones: funciones de importaciones."""

import hashlib
import csv
import io
import json
import math
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import unicodedata
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from .base import LOCAL_TZ, clean_text, create_audit, decimal_or_none, normalize_inventory_code, parse_dt, sha256_data, stable_json
from .inventario import get_inventory_item_by_code, get_tipo_molde, release_inventory_mold, serialize_inventory_item
from .muestras import create_sample_from_payload

def normalize_csv_key(value: str | None) -> str:
    text_value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", text_value.lower()).strip()

def detect_csv_text(raw: bytes) -> tuple[str, str]:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"

def detect_csv_dialect(text_value: str):
    sample = text_value[:8192]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        class Fallback(csv.excel):
            delimiter = ","

        return Fallback

def json_data(value: str | None, default):
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default

def map_csv_columns(headers: list[str]) -> dict:
    mapped: dict[str, str] = {}
    unmapped: list[str] = []
    duplicates: list[str] = []
    seen: set[str] = set()
    for header in headers:
        normalized = normalize_csv_key(header)
        if normalized in seen:
            duplicates.append(header)
        seen.add(normalized)
        canonical = CSV_ALIAS_TO_FIELD.get(normalized)
        if canonical and canonical not in mapped:
            mapped[canonical] = header
        elif not canonical:
            unmapped.append(header)
    required = ["cliente", "obra", "fecha_muestreo"]
    missing = [field for field in required if field not in mapped]
    ambiguous = [field for field, aliases in CSV_FIELD_ALIASES.items() if sum(1 for header in headers if normalize_csv_key(header) in {normalize_csv_key(alias) for alias in aliases}) > 1 and field not in mapped]
    return {"mapped": mapped, "unmapped": unmapped, "duplicates": duplicates, "missing_required": missing, "ambiguous": ambiguous}

def legacy_value(row: dict, *aliases: str) -> str:
    lookup = {normalize_csv_key(key): value for key, value in row.items()}
    for alias in aliases:
        value = lookup.get(normalize_csv_key(alias))
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""

def split_legacy_codes(value: str | None) -> list[str]:
    if not value:
        return []
    parts = re.split(r"[,;\n\r|]+", str(value))
    return [part.strip() for part in parts if part and part.strip()]

def combine_legacy_datetime(date_value: str | None, time_value: str | None) -> str | None:
    if not date_value:
        return None
    text_date = str(date_value).strip()
    text_time = str(time_value or "").strip()
    if not text_time:
        try:
            parsed = parse_dt(text_date)
            return parsed.isoformat() if parsed else None
        except ValueError:
            return None
    try:
        parsed = parse_dt(f"{text_date} {text_time}")
        return parsed.isoformat() if parsed else None
    except ValueError:
        return None

def clean_legacy_identifier(value: str | None) -> str:
    text_value = re.sub(r"[^A-Za-z0-9_-]+", "-", str(value or "").strip()).strip("-")
    return text_value or uuid.uuid4().hex[:8]

def legacy_mold_family(row: dict) -> tuple[str, list[str]]:
    mold_sources = [
        ("E-15x30", legacy_value(row, "E-15x30")),
        ("e-10x20", legacy_value(row, "e-10x20")),
        ("V-50", legacy_value(row, "V-50")),
    ]
    for tipo_molde, raw_codes in mold_sources:
        codes = split_legacy_codes(raw_codes)
        if codes:
            return tipo_molde, codes
    if normalize_csv_key(legacy_value(row, "Cilindro 10x20cm")) in {"y", "si", "x"}:
        return "e-10x20", []
    if normalize_csv_key(legacy_value(row, "Viga 50x15x15cm")) in {"y", "si", "x"}:
        return "V-50", []
    return "E-15x30", []

def appsheet_specimens_from_row(row: dict, normalized: dict) -> list[dict]:
    is_appsheet_row = bool(
        normalized.get("legacy_muestra_id")
        or normalized.get("no_especimenes")
        or legacy_value(row, "E-15x30", "e-10x20", "V-50")
        or legacy_value(row, "Especimen 1 (Dias)", "Especimen 1 (D as)")
    )
    if not is_appsheet_row:
        return []
    tipo_molde, mold_codes = legacy_mold_family(row)
    ages = []
    assay_dates = []
    for index in range(1, 5):
        age_value = legacy_value(row, f"Especimen {index} (Dias)", f"Especimen {index} (D as)")
        if age_value:
            ages.append(int(decimal_or_none(age_value) or 0))
        assay_dates.append(legacy_value(row, f"Fecha de Ensaye-Cilindro {index}"))
    count_value = decimal_or_none(normalized.get("no_especimenes") or legacy_value(row, "No Especimenes"))
    count = int(count_value or max(len(ages), len(mold_codes), 1))
    if count <= 0:
        count = max(len(ages), len(mold_codes), 1)
    legacy_id = normalized.get("legacy_muestra_id")
    sample_code = normalized.get("codigo_muestra")
    specimens = []
    for index in range(1, count + 1):
        edad = ages[index - 1] if index - 1 < len(ages) and ages[index - 1] > 0 else int(decimal_or_none(normalized.get("edad_programada_dias")) or 28)
        specimen_code = f"{sample_code}-C{index:02d}" if sample_code else None
        specimens.append(
            {
                "row_number": None,
                "numero_consecutivo": index,
                "tipo_molde_codigo": tipo_molde,
                "inventario_item_codigo": mold_codes[index - 1] if index - 1 < len(mold_codes) else None,
                "codigo_especimen": specimen_code,
                "codigo_fisico": specimen_code,
                "edad_programada_dias": edad,
                "fecha_ensaye": assay_dates[index - 1] if index - 1 < len(assay_dates) else None,
                "legacy_muestra_id": legacy_id,
            }
        )
    return specimens

def logistics_order_errors(normalized: dict) -> list[str]:
    sequence = [
        ("salida_planta", "salida planta"),
        ("llegada_obra", "llegada obra"),
        ("inicio_descarga", "inicio descarga"),
        ("fin_descarga", "fin descarga"),
    ]
    parsed: list[tuple[str, str, datetime]] = []
    errors: list[str] = []
    for field, label in sequence:
        value = normalized.get(field)
        if not value:
            continue
        try:
            parsed_value = parse_dt(value)
        except ValueError:
            errors.append(f"Hora invalida en {label}")
            continue
        if parsed_value:
            parsed.append((field, label, parsed_value))
    for (_, prev_label, prev_value), (_, next_label, next_value) in zip(parsed, parsed[1:]):
        if prev_value > next_value:
            errors.append(f"Tiempos de logistica fuera de orden: {prev_label} es posterior a {next_label}")
    return errors

def mixture_value_errors(normalized: dict) -> list[str]:
    checks = [
        ("resistencia_diseno_kg_cm2", "f'c", lambda value: value > 0, "debe ser mayor a cero"),
        ("volumen_m3", "volumen", lambda value: value >= 0, "no puede ser negativo"),
        ("tma_mm", "TMA", lambda value: value > 0, "debe ser mayor a cero"),
        ("contenido_aire_pct", "contenido de aire", lambda value: 0 <= value <= 15, "debe estar entre 0 y 15"),
        ("temperatura_concreto_c", "temperatura de concreto", lambda value: 0 <= value <= 60, "debe estar entre 0 y 60 C"),
    ]
    errors: list[str] = []
    for field, label, predicate, message in checks:
        raw_value = normalized.get(field)
        if raw_value in {None, ""}:
            continue
        value = decimal_or_none(raw_value)
        if value is None:
            errors.append(f"Valor invalido en {label}")
        elif not predicate(value):
            errors.append(f"Valor invalido en {label}: {message}")
    return errors

def normalize_import_row(row: dict, mapping: dict) -> dict:
    mapped = mapping.get("mapped") or {}
    normalized = {}
    for field, header in mapped.items():
        value = row.get(header)
        normalized[field] = str(value).strip() if value is not None else ""
    legacy_id = normalized.get("legacy_muestra_id") or legacy_value(row, "ID_Muestra", "ID Muestra")
    if legacy_id:
        normalized["legacy_muestra_id"] = legacy_id
        normalized["codigo_muestra"] = f"CSV-{clean_legacy_identifier(legacy_id)}"
    elif normalized.get("numero_muestra_legacy") and re.search(r"[A-Za-z]", normalized["numero_muestra_legacy"]):
        normalized["codigo_muestra"] = normalized["numero_muestra_legacy"].strip()
    elif not normalized.get("codigo_muestra"):
        row_number = legacy_value(row, "_RowNumber")
        if row_number:
            normalized["codigo_muestra"] = f"CSV-ROW-{clean_legacy_identifier(row_number)}"
    for field, aliases in {
        "laboratorista": ("Laboratorista de Campo",),
        "resistencia_diseno_kg_cm2": ("fc (Kg/cm2)",),
        "cemento": ("Cemento",),
        "tipo_concreto": ("Tipo de Concreto",),
        "revenimiento_nominal_cm": ("Revenimiento (cm)",),
        "revenimiento_obtenido_cm": ("Revenimiento obtenido 1 (cm)",),
        "temperatura_ambiente_c": ("Temp. Ambiente (C)",),
        "temperatura_concreto_c": ("Temp. Concreto (C)",),
        "contenido_aire_pct": ("Contenido aire %",),
        "no_especimenes": ("No Especimenes",),
    }.items():
        if not normalized.get(field):
            normalized[field] = legacy_value(row, *aliases)
    for field, header in {
        "salida_planta": "Salida Planta",
        "llegada_obra": "Llegada Obra",
        "inicio_descarga": "Inicio Descarga",
        "fin_descarga": "Fin Descarga",
    }.items():
        raw_time = normalized.get(field) or legacy_value(row, header)
        if raw_time:
            try:
                parsed_time = parse_dt(raw_time)
                normalized[field] = parsed_time.isoformat() if parsed_time else None
            except ValueError:
                normalized[field] = combine_legacy_datetime(normalized.get("fecha_muestreo"), raw_time)
    if normalized.get("fecha_muestreo"):
        try:
            parsed = parse_dt(normalized["fecha_muestreo"])
            normalized["fecha_muestreo"] = parsed.isoformat() if parsed else normalized["fecha_muestreo"]
        except ValueError:
            pass
    normalized.setdefault("tipo_molde_codigo", "E-15x30")
    if normalize_csv_key(normalized.get("tipo_molde_codigo")) in {"15x30", "e 15x30", "e 15 x 30"}:
        normalized["tipo_molde_codigo"] = "E-15x30"
    if normalize_csv_key(normalized.get("tipo_molde_codigo")) in {"10x20", "e 10x20", "e 10 x 20"}:
        normalized["tipo_molde_codigo"] = "e-10x20"
    if normalize_csv_key(normalized.get("tipo_molde_codigo")) in {"v50", "v 50", "viga", "v 50x15x15"}:
        normalized["tipo_molde_codigo"] = "V-50"
    normalized["specimens"] = appsheet_specimens_from_row(row, normalized)
    return normalized

def row_validation_errors(normalized: dict, mapping: dict) -> list[str]:
    errors = []
    for field in mapping.get("missing_required") or []:
        errors.append(f"Columna requerida no detectada: {field}")
    for field, label in [("cliente", "cliente"), ("obra", "obra"), ("fecha_muestreo", "fecha de muestreo")]:
        if not normalized.get(field):
            errors.append(f"Fila sin {label}")
    if normalized.get("fecha_muestreo"):
        try:
            parse_dt(normalized["fecha_muestreo"])
        except Exception:
            errors.append("Fecha de muestreo invalida")
    if normalized.get("edad_programada_dias"):
        try:
            if int(float(normalized["edad_programada_dias"])) <= 0:
                errors.append("Edad programada debe ser mayor a cero")
        except ValueError:
            errors.append("Edad programada invalida")
    if normalized.get("numero_especimen"):
        try:
            if int(float(normalized["numero_especimen"])) <= 0:
                errors.append("Numero de especimen debe ser mayor a cero")
        except ValueError:
            errors.append("Numero de especimen invalido")
    specimens = normalized.get("specimens") or []
    if specimens:
        for specimen in specimens:
            try:
                if int(specimen.get("edad_programada_dias") or 0) <= 0:
                    errors.append(f"Edad programada invalida en especimen {specimen.get('numero_consecutivo')}")
            except (TypeError, ValueError):
                errors.append(f"Edad programada invalida en especimen {specimen.get('numero_consecutivo')}")
    if normalized.get("resistencia_kg_cm2"):
        try:
            decimal_or_none(normalized["resistencia_kg_cm2"])
        except Exception:
            errors.append("Resistencia invalida")
    errors.extend(mixture_value_errors(normalized))
    errors.extend(logistics_order_errors(normalized))
    return errors

def serialize_import(importacion: m.ImportacionCsv, include_rows: bool = False) -> dict:
    payload = {
        "id": importacion.id,
        "nombre_original": importacion.nombre_original,
        "sha256": importacion.sha256,
        "encoding": importacion.encoding,
        "delimiter": importacion.delimiter,
        "estado": importacion.estado.value,
        "total_filas": importacion.total_filas,
        "filas_validas": importacion.filas_validas,
        "filas_error": importacion.filas_error,
        "columnas": json_data(importacion.columnas_json, []),
        "mapeo": json_data(importacion.mapeo_json, {}),
        "sample_rows": json_data(importacion.sample_rows_json, []),
        "errores": json_data(importacion.errores_json, []),
        "resumen": json_data(importacion.resumen_json, {}),
        "created_at": parse_dt(importacion.created_at).isoformat() if importacion.created_at else None,
        "executed_at": parse_dt(importacion.executed_at).isoformat() if importacion.executed_at else None,
    }
    if include_rows:
        payload["filas"] = [
            {
                "id": row.id,
                "row_number": row.row_number,
                "row_hash": row.row_hash,
                "estado": row.estado.value,
                "payload": json_data(row.payload_json, {}),
                "normalized": json_data(row.normalized_json, {}),
                "errores": json_data(row.errores_json, []),
                "created_entity": json_data(row.created_entity_json, {}),
            }
            for row in sorted(importacion.filas, key=lambda item: item.row_number)
        ]
    return payload

def analyze_csv_import(db: Session, raw: bytes, filename: str, actor_id: str | None = None) -> m.ImportacionCsv:
    if not raw:
        raise HTTPException(status_code=422, detail="Archivo CSV vacio")
    file_hash = hashlib.sha256(raw).hexdigest()
    existing = db.scalar(select(m.ImportacionCsv).where(m.ImportacionCsv.sha256 == file_hash))
    if existing:
        if existing.estado not in {m.ImportacionCsvEstado.importada, m.ImportacionCsvEstado.importada_con_errores}:
            reprocess_csv_import_rows(db, existing)
        return existing
    text_value, encoding = detect_csv_text(raw)
    dialect = detect_csv_dialect(text_value)
    reader = csv.DictReader(io.StringIO(text_value), dialect=dialect)
    headers = [header or "" for header in (reader.fieldnames or [])]
    if not headers or all(not header.strip() for header in headers):
        raise HTTPException(status_code=422, detail="CSV sin encabezados")
    mapping = map_csv_columns(headers)
    rows = list(reader)
    if not rows:
        raise HTTPException(status_code=422, detail="CSV sin filas de datos")
    importacion = m.ImportacionCsv(
        nombre_original=clean_text(filename or "importacion.csv", "nombre_original", 240) or "importacion.csv",
        sha256=file_hash,
        encoding=encoding,
        delimiter=dialect.delimiter,
        estado=m.ImportacionCsvEstado.analizada,
        total_filas=len(rows),
        columnas_json=stable_json(headers),
        mapeo_json=stable_json(mapping),
        sample_rows_json=stable_json(rows[:5]),
        created_by_id=actor_id,
    )
    db.add(importacion)
    db.flush()
    valid = 0
    invalid = 0
    global_errors = []
    if mapping["missing_required"]:
        global_errors.append({"tipo": "columnas_requeridas", "detalle": mapping["missing_required"]})
    for index, row in enumerate(rows, start=2):
        normalized = normalize_import_row(row, mapping)
        errors = row_validation_errors(normalized, mapping)
        if errors:
            invalid += 1
            state = m.ImportacionFilaEstado.error_validacion
        else:
            valid += 1
            state = m.ImportacionFilaEstado.valida
        row_hash = sha256_data({"row_number": index, "row": row})
        db.add(
            m.ImportacionFila(
                importacion_id=importacion.id,
                row_number=index,
                row_hash=row_hash,
                payload_json=stable_json(row),
                normalized_json=stable_json(normalized),
                estado=state,
                errores_json=stable_json(errors),
            )
        )
    db.flush()
    db.refresh(importacion)
    importacion.filas_validas = valid
    importacion.filas_error = invalid
    importacion.errores_json = stable_json(global_errors)
    importacion.resumen_json = stable_json(import_preview_summary(db, importacion, dry_run=True))
    create_audit(db, actor_id, "importaciones_csv", importacion.id, "analizar", after={"sha256": file_hash, "total_filas": len(rows)})
    db.flush()
    return importacion

def reprocess_csv_import_rows(db: Session, importacion: m.ImportacionCsv) -> m.ImportacionCsv:
    if importacion.estado in {m.ImportacionCsvEstado.importada, m.ImportacionCsvEstado.importada_con_errores}:
        return importacion
    headers = json_data(importacion.columnas_json, [])
    mapping = map_csv_columns(headers)
    valid = 0
    invalid = 0
    global_errors = []
    if mapping["missing_required"]:
        global_errors.append({"tipo": "columnas_requeridas", "detalle": mapping["missing_required"]})
    for row in importacion.filas:
        if row.estado == m.ImportacionFilaEstado.importada:
            valid += 1
            continue
        raw = json_data(row.payload_json, {})
        normalized = normalize_import_row(raw, mapping)
        errors = row_validation_errors(normalized, mapping)
        row.normalized_json = stable_json(normalized)
        row.errores_json = stable_json(errors)
        if errors:
            invalid += 1
            row.estado = m.ImportacionFilaEstado.error_validacion
        else:
            valid += 1
            row.estado = m.ImportacionFilaEstado.valida
    importacion.mapeo_json = stable_json(mapping)
    importacion.filas_validas = valid
    importacion.filas_error = invalid
    importacion.errores_json = stable_json(global_errors)
    importacion.resumen_json = stable_json(import_preview_summary(db, importacion, dry_run=True))
    db.flush()
    return importacion

def import_preview_summary(db: Session, importacion: m.ImportacionCsv, dry_run: bool = True) -> dict:
    valid_rows = [row for row in importacion.filas if row.estado != m.ImportacionFilaEstado.error_validacion]
    grouped = group_import_rows(valid_rows)
    return {
        "dry_run": dry_run,
        "filas_validas": len(valid_rows),
        "filas_error": len(importacion.filas) - len(valid_rows),
        "clientes_estimados": len({(json_data(row.normalized_json, {}).get("cliente") or "").strip().lower() for row in valid_rows if json_data(row.normalized_json, {}).get("cliente")}),
        "obras_estimadas": len({((json_data(row.normalized_json, {}).get("cliente") or "").strip().lower(), (json_data(row.normalized_json, {}).get("obra") or "").strip().lower()) for row in valid_rows if json_data(row.normalized_json, {}).get("obra")}),
        "remisiones_estimadas": len({sample["remision_key"] for sample in grouped}),
        "muestras_estimadas": len(grouped),
        "especimenes_estimados": sum(len(sample["specimens"]) for sample in grouped),
        "resultados_estimados": sum(1 for sample in grouped for specimen in sample["specimens"] if specimen.get("resistencia_kg_cm2") or specimen.get("carga_maxima_kgf")),
    }

def group_import_rows(rows: list[m.ImportacionFila]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for row in sorted(rows, key=lambda item: item.row_number):
        data = json_data(row.normalized_json, {})
        sample_key = data.get("codigo_muestra") or data.get("legacy_muestra_id") or "|".join(
            [
                data.get("cliente") or "",
                data.get("obra") or "",
                data.get("numero_remision") or "",
                data.get("fecha_muestreo") or "",
                data.get("elemento") or "",
            ]
        )
        if sample_key in grouped and data.get("specimens"):
            data = dict(data)
            sample_key = f"{sample_key}-ROW-{row.row_number}"
            if data.get("codigo_muestra"):
                data["codigo_muestra"] = f"{data['codigo_muestra']}-R{row.row_number}"
                adjusted_specimens = []
                for specimen_data in data.get("specimens") or []:
                    specimen = dict(specimen_data)
                    suffix = f"C{int(specimen.get('numero_consecutivo') or len(adjusted_specimens) + 1):02d}"
                    specimen["codigo_especimen"] = f"{data['codigo_muestra']}-{suffix}"
                    specimen["codigo_fisico"] = specimen["codigo_especimen"]
                    adjusted_specimens.append(specimen)
                data["specimens"] = adjusted_specimens
        remision_key = "|".join([data.get("obra") or "", data.get("numero_remision") or "", data.get("concretera") or "", (data.get("fecha_muestreo") or "")[:10]])
        if sample_key not in grouped:
            grouped[sample_key] = {
                "sample_key": sample_key,
                "remision_key": remision_key,
                "base": data,
                "row_ids": [],
                "row_numbers": [],
                "specimens": [],
            }
        grouped[sample_key]["row_ids"].append(row.id)
        grouped[sample_key]["row_numbers"].append(row.row_number)
        if data.get("specimens"):
            for specimen_data in data["specimens"]:
                specimen = dict(specimen_data)
                specimen["row_id"] = row.id
                specimen["row_number"] = row.row_number
                specimen["resistencia_kg_cm2"] = data.get("resistencia_kg_cm2") or specimen.get("resistencia_kg_cm2")
                specimen["carga_maxima_kgf"] = data.get("carga_maxima_kgf") or specimen.get("carga_maxima_kgf")
                grouped[sample_key]["specimens"].append(specimen)
        else:
            specimen = {
                "row_id": row.id,
                "row_number": row.row_number,
                "numero_consecutivo": int(float(data.get("numero_especimen") or len(grouped[sample_key]["specimens"]) + 1)),
                "tipo_molde_codigo": data.get("tipo_molde_codigo") or "E-15x30",
                "inventario_item_codigo": data.get("inventario_item_codigo") or None,
                "codigo_especimen": data.get("codigo_especimen") or None,
                "codigo_fisico": data.get("codigo_especimen") or None,
                "edad_programada_dias": int(float(data.get("edad_programada_dias") or 28)),
                "resistencia_kg_cm2": data.get("resistencia_kg_cm2") or None,
                "carga_maxima_kgf": data.get("carga_maxima_kgf") or None,
                "fecha_ensaye": data.get("fecha_ensaye") or None,
            }
            grouped[sample_key]["specimens"].append(specimen)
    return list(grouped.values())

def preview_csv_import(db: Session, importacion: m.ImportacionCsv, actor_id: str | None = None) -> dict:
    reprocess_csv_import_rows(db, importacion)
    summary = import_preview_summary(db, importacion, dry_run=True)
    rows = [
        {
            "sample_key": sample["sample_key"],
            "row_numbers": sample["row_numbers"],
            "cliente": sample["base"].get("cliente"),
            "obra": sample["base"].get("obra"),
            "remision": sample["base"].get("numero_remision"),
            "codigo_muestra": sample["base"].get("codigo_muestra"),
            "especimenes": len(sample["specimens"]),
            "acciones": ["crear_o_reusar_cliente", "crear_o_reusar_obra", "crear_o_reusar_remision", "crear_o_reusar_muestra"],
        }
        for sample in group_import_rows([row for row in importacion.filas if row.estado != m.ImportacionFilaEstado.error_validacion])[:50]
    ]
    importacion.estado = m.ImportacionCsvEstado.preview_generado
    importacion.resumen_json = stable_json(summary)
    create_audit(db, actor_id, "importaciones_csv", importacion.id, "previsualizar", after=summary)
    db.flush()
    return {"importacion": serialize_import(importacion), "summary": summary, "preview_rows": rows}

def find_or_create_import_inventory_item(db: Session, code: str | None, tipo_molde_codigo: str, actor_id: str | None = None) -> m.InventarioItem | None:
    if not code:
        return None
    found = get_inventory_item_by_code(db, code)
    if found:
        return found
    tipo_molde = get_tipo_molde(db, tipo_molde_codigo or "E-15x30")
    ubicacion = db.scalar(select(m.UbicacionLaboratorio).where(m.UbicacionLaboratorio.codigo == "RECEPCION"))
    item = m.InventarioItem(
        codigo=code,
        codigo_normalizado=normalize_inventory_code(code),
        categoria=m.InventarioCategoria.molde_viga if tipo_molde.familia == m.FamiliaEspecimen.viga else m.InventarioCategoria.molde_cilindro,
        tipo_molde_id=tipo_molde.id,
        ubicacion_actual_id=ubicacion.id if ubicacion else None,
        estado=m.InventarioEstado.disponible,
        condicion=m.InventarioCondicion.bueno,
        fecha_alta=datetime.now(LOCAL_TZ).date(),
        observaciones="Creado por migracion CSV historica",
    )
    db.add(item)
    db.flush()
    create_audit(db, actor_id, "inventario_items", item.id, "crear_importacion_csv", after=serialize_inventory_item(item))
    return item

def record_legacy_map(db: Session, importacion_id: str, fila_id: str | None, legacy_tipo: str, legacy_key: str | None, entidad: str, entidad_id: str, accion: str, metadata: dict | None = None):
    if not legacy_key:
        return
    existing = db.scalar(
        select(m.ImportacionMapeoLegacy).where(
            m.ImportacionMapeoLegacy.importacion_id == importacion_id,
            m.ImportacionMapeoLegacy.legacy_tipo == legacy_tipo,
            m.ImportacionMapeoLegacy.legacy_key == str(legacy_key),
        )
    )
    if existing:
        return
    db.add(
        m.ImportacionMapeoLegacy(
            importacion_id=importacion_id,
            fila_id=fila_id,
            legacy_tipo=legacy_tipo,
            legacy_key=str(legacy_key),
            entidad=entidad,
            entidad_id=entidad_id,
            accion=accion,
            metadata_json=stable_json(metadata or {}),
        )
    )

def release_imported_sample_molds(db: Session, muestra: m.MuestraCampo, actor_id: str | None):
    specimens = db.scalars(
        select(m.Especimen)
        .options(selectinload(m.Especimen.asignaciones_molde).selectinload(m.AsignacionMoldeEspecimen.inventario_item))
        .where(m.Especimen.muestra_id == muestra.id)
    ).all()
    for specimen in specimens:
        has_active = any(assignment.released_at is None for assignment in specimen.asignaciones_molde)
        if has_active:
            release_inventory_mold(
                db,
                specimen,
                actor_id,
                m.InventarioEstado.disponible,
                "Liberado automaticamente por migracion CSV historica",
            )
    db.flush()

def execute_csv_import(db: Session, importacion: m.ImportacionCsv, actor_id: str | None = None) -> dict:
    reprocess_csv_import_rows(db, importacion)
    valid_rows = [row for row in importacion.filas if row.estado != m.ImportacionFilaEstado.error_validacion]
    grouped = group_import_rows(valid_rows)
    summary = {"muestras_creadas": 0, "muestras_reusadas": 0, "especimenes": 0, "resultados_creados": 0, "filas_error": importacion.filas_error, "errores": []}
    for sample_group in grouped:
        base = sample_group["base"]
        try:
            for specimen in sample_group["specimens"]:
                find_or_create_import_inventory_item(db, specimen.get("inventario_item_codigo"), specimen.get("tipo_molde_codigo") or "E-15x30", actor_id)
            existing = None
            if base.get("codigo_muestra"):
                existing = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.codigo_muestra == base["codigo_muestra"]))
            if existing:
                muestra = existing
                summary["muestras_reusadas"] += 1
            else:
                sample_payload = {
                    "local_id": sha256_data({"importacion_id": importacion.id, "sample_key": sample_group["sample_key"]})[:40],
                    "estado": "cerrada_en_campo",
                    "fecha_muestreo": base.get("fecha_muestreo"),
                    "localizacion": base.get("localizacion"),
                    "procedencia": base.get("procedencia"),
                    "elemento": base.get("elemento") or "Elemento migrado",
                    "observaciones": "Migrado desde CSV historico. " + (base.get("observaciones") or ""),
                    "codigo_muestra": base.get("codigo_muestra") or None,
                    "cliente": {"codigo": base.get("cliente_codigo") or None, "razon_social": base.get("cliente") or "Cliente migrado"},
                    "obra": {"codigo": base.get("obra_codigo") or None, "nombre": base.get("obra") or "Obra migrada", "localizacion": base.get("localizacion") or None},
                    "laboratorista": {"nombre": base.get("laboratorista") or "Migracion CSV", "rol": "laboratorista_campo", "email": "migracion.csv@lims.local"},
                    "residente": {"nombre": base.get("residente"), "rol": "residente_obra"} if base.get("residente") else None,
                    "remision": {
                        "numero_remision": base.get("numero_remision") or f"CSV-{sample_group['sample_key'][:32]}",
                        "concretera": {"nombre": base.get("concretera")} if base.get("concretera") else None,
                        "camion": base.get("camion"),
                        "volumen_m3": base.get("volumen_m3"),
                        "fecha_colado": base.get("fecha_muestreo"),
                    },
                    "mezcla": {
                        "concretera": {"nombre": base.get("concretera")} if base.get("concretera") else None,
                        "remision": base.get("numero_remision"),
                        "camion": base.get("camion"),
                        "volumen_m3": base.get("volumen_m3"),
                        "cemento": base.get("cemento"),
                        "tipo_concreto": base.get("tipo_concreto"),
                        "resistencia_diseno_kg_cm2": base.get("resistencia_diseno_kg_cm2") or 250,
                        "tma_mm": base.get("tma_mm"),
                        "revenimiento_nominal_cm": base.get("revenimiento_nominal_cm"),
                        "revenimiento_obtenido_cm": base.get("revenimiento_obtenido_cm"),
                        "contenido_aire_pct": base.get("contenido_aire_pct"),
                        "temperatura_ambiente_c": base.get("temperatura_ambiente_c"),
                        "temperatura_concreto_c": base.get("temperatura_concreto_c"),
                    },
                    "tiempos": {
                        "salida_planta": base.get("salida_planta"),
                        "llegada_obra": base.get("llegada_obra"),
                        "inicio_descarga": base.get("inicio_descarga"),
                        "fin_descarga": base.get("fin_descarga"),
                    },
                    "especimenes": [
                        {k: v for k, v in specimen.items() if k in {"numero_consecutivo", "tipo_molde_codigo", "inventario_item_codigo", "codigo_especimen", "codigo_fisico", "edad_programada_dias"} and v}
                        for specimen in sample_group["specimens"]
                    ],
                    "evidencias": [
                        {
                            "tipo": "documento",
                            "storage_key": f"legacy/csv/{importacion.id}/{sample_group['sample_key']}",
                            "mime_type": "application/json",
                            "sha256": sha256_data(sample_group),
                            "metadata": {"schema": "legacy-csv-row-v1", "row_numbers": sample_group["row_numbers"]},
                        }
                    ],
                }
                muestra = create_sample_from_payload(db, sample_payload, f"csv-import-{importacion.id}", actor_id)
                release_imported_sample_molds(db, muestra, actor_id)
                summary["muestras_creadas"] += 1
            record_legacy_map(db, importacion.id, sample_group["row_ids"][0], "muestra", base.get("codigo_muestra") or sample_group["sample_key"], "muestras_campo", muestra.id, "reusada" if existing else "creada")
            specimen_by_code = {specimen.codigo_especimen: specimen for specimen in muestra.especimenes}
            specimen_by_number = {specimen.numero_consecutivo: specimen for specimen in muestra.especimenes}
            for specimen_data in sample_group["specimens"]:
                specimen = specimen_by_code.get(specimen_data.get("codigo_especimen")) or specimen_by_number.get(specimen_data["numero_consecutivo"])
                if specimen:
                    summary["especimenes"] += 1
                    record_legacy_map(db, importacion.id, specimen_data["row_id"], "especimen", specimen_data.get("codigo_especimen") or f"{sample_group['sample_key']}#{specimen_data['numero_consecutivo']}", "especimenes", specimen.id, "creado_o_reusado")
                    if (specimen_data.get("resistencia_kg_cm2") or specimen_data.get("carga_maxima_kgf")) and not specimen.resultado:
                        result = m.ResultadoEnsaye(
                            especimen_id=specimen.id,
                            tipo_ensaye=m.TipoEnsaye.compresion,
                            fecha_ensaye=parse_dt(specimen_data.get("fecha_ensaye")) or parse_dt(specimen.fecha_ruptura_programada) or datetime.now(LOCAL_TZ),
                            operador_id=muestra.laboratorista_campo_id,
                            carga_maxima_kgf=decimal_or_none(specimen_data.get("carga_maxima_kgf")),
                            resistencia_kg_cm2=decimal_or_none(specimen_data.get("resistencia_kg_cm2")),
                            estado=m.ResultadoEstado.capturado,
                            observaciones="Migrado desde CSV historico",
                        )
                        db.add(result)
                        summary["resultados_creados"] += 1
            for row_id in sample_group["row_ids"]:
                row = db.get(m.ImportacionFila, row_id)
                if row:
                    row.estado = m.ImportacionFilaEstado.importada
                    row.created_entity_json = stable_json({"muestra_id": muestra.id, "codigo_muestra": muestra.codigo_muestra})
        except Exception as exc:
            summary["filas_error"] += len(sample_group["row_ids"])
            summary["errores"].append({"sample_key": sample_group["sample_key"], "error": str(exc)})
            for row_id in sample_group["row_ids"]:
                row = db.get(m.ImportacionFila, row_id)
                if row:
                    row.estado = m.ImportacionFilaEstado.error_validacion
                    row.errores_json = stable_json([str(exc)])
    importacion.estado = m.ImportacionCsvEstado.importada_con_errores if summary["filas_error"] else m.ImportacionCsvEstado.importada
    importacion.executed_by_id = actor_id
    importacion.executed_at = datetime.now(LOCAL_TZ)
    importacion.resumen_json = stable_json(summary)
    create_audit(db, actor_id, "importaciones_csv", importacion.id, "ejecutar", after=summary)
    db.flush()
    return {"importacion": serialize_import(importacion), "summary": summary}

def import_errors_csv(importacion: m.ImportacionCsv) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["row_number", "estado", "errores", "payload"])
    for row in sorted(importacion.filas, key=lambda item: item.row_number):
        if row.estado in {m.ImportacionFilaEstado.error_validacion, m.ImportacionFilaEstado.omitida}:
            writer.writerow([row.row_number, row.estado.value, "; ".join(json_data(row.errores_json, [])), row.payload_json])
    return output.getvalue()


CSV_FIELD_ALIASES = {
    "cliente": ["cliente", "razon social", "razon_social", "nombre cliente"],
    "cliente_codigo": ["codigo cliente", "cliente codigo", "cod cliente"],
    "obra": ["obra", "proyecto", "nombre obra"],
    "obra_codigo": ["codigo obra", "obra codigo", "cod obra"],
    "localizacion": ["localizacion", "ubicacion obra", "direccion obra"],
    "procedencia": ["procedencia"],
    "elemento": ["elemento", "estructura", "elemento colado"],
    "laboratorista": ["laboratorista", "tecnico", "laboratorista campo", "tecnico campo"],
    "residente": ["residente", "residente obra", "residente de obra"],
    "fecha_muestreo": ["fecha muestreo", "fecha de muestreo", "fecha", "fecha colado"],
    "numero_remision": ["remision", "no remision", "numero remision", "num remision", "remisión"],
    "concretera": ["concretera", "proveedor", "planta", "suministrador"],
    "camion": ["camion", "camión", "unidad"],
    "volumen_m3": ["volumen", "volumen m3", "m3"],
    "codigo_muestra": ["id muestra", "no muestra", "muestra", "codigo muestra", "folio muestra"],
    "numero_especimen": ["especimen", "espécimen", "no especimen", "numero especimen", "cilindro"],
    "codigo_especimen": ["codigo especimen", "codigo cilindro", "id especimen", "id cilindro"],
    "tipo_molde_codigo": ["molde", "tipo molde", "tipo cilindro", "tipo especimen"],
    "inventario_item_codigo": ["cilindro fisico", "molde fisico", "codigo molde", "inventario", "numero cilindro"],
    "edad_programada_dias": ["edad", "edad dias", "dias", "edad programada"],
    "resistencia_diseno_kg_cm2": ["fc", "f'c", "f c", "resistencia diseno", "resistencia diseño"],
    "tma_mm": ["tma", "tma mm"],
    "revenimiento_nominal_cm": ["revenimiento nominal", "rev nominal"],
    "revenimiento_obtenido_cm": ["revenimiento obtenido", "rev obtenido", "revenimiento"],
    "temperatura_ambiente_c": ["temp ambiente", "temperatura ambiente"],
    "temperatura_concreto_c": ["temp concreto", "temperatura concreto"],
    "fecha_ensaye": ["fecha ensaye", "fecha ruptura", "fecha de ensaye"],
    "resistencia_kg_cm2": ["resistencia", "resultado", "kg cm2", "kg/cm2"],
    "carga_maxima_kgf": ["carga maxima", "carga máxima", "carga kgf"],
    "observaciones": ["observaciones", "comentarios", "notas"],
}

CSV_FIELD_ALIASES["codigo_muestra"] = ["codigo muestra", "folio muestra"]
CSV_FIELD_ALIASES.update(
    {
        "legacy_muestra_id": ["id muestra", "id_muestra"],
        "numero_muestra_legacy": ["no muestra", "numero muestra"],
        "laboratorista": CSV_FIELD_ALIASES["laboratorista"] + ["laboratorista de campo"],
        "edad_programada_dias": CSV_FIELD_ALIASES["edad_programada_dias"] + ["edad cilindro"],
        "resistencia_diseno_kg_cm2": CSV_FIELD_ALIASES["resistencia_diseno_kg_cm2"] + ["fc kg cm2", "f c kg cm2", "resistencia diseno kg cm2"],
        "cemento": ["cemento"],
        "tipo_concreto": ["tipo de concreto", "tipo concreto"],
        "revenimiento_nominal_cm": CSV_FIELD_ALIASES["revenimiento_nominal_cm"] + ["revenimiento cm"],
        "revenimiento_obtenido_cm": CSV_FIELD_ALIASES["revenimiento_obtenido_cm"] + ["revenimiento obtenido 1 cm"],
        "temperatura_ambiente_c": CSV_FIELD_ALIASES["temperatura_ambiente_c"] + ["temp ambiente c"],
        "temperatura_concreto_c": CSV_FIELD_ALIASES["temperatura_concreto_c"] + ["temp concreto c"],
        "contenido_aire_pct": ["contenido aire", "contenido aire pct"],
        "salida_planta": ["salida planta"],
        "llegada_obra": ["llegada obra"],
        "inicio_descarga": ["inicio descarga"],
        "fin_descarga": ["fin descarga"],
        "no_especimenes": ["no especimenes", "numero especimenes"],
    }
)



CSV_ALIAS_TO_FIELD = {
    normalize_csv_key(alias): field
    for field, aliases in CSV_FIELD_ALIASES.items()
    for alias in aliases
}
