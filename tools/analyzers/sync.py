"""Análisis del subsistema offline-first: entidades sincronizables e idempotencia."""

from __future__ import annotations

import re

from .base import Context

NAME = "sync"
LABEL = "Sync offline"

ENTITY_RE = re.compile(r'entity\s*(?:==|!=)\s*"([a-z_]+)"')
KNOWN_ENTITIES = ["clientes", "obras", "personal", "remisiones", "muestras_campo"]
SYNC_FIELDS = ("origen_dispositivo_id", "client_local_id", "sync_version")
CONFLICT_RE = re.compile(r'"([a-z_]+conflicto[a-z_]*|conflicto_[a-z_]+)"')


def _find_entity_files(ctx: Context) -> list[str]:
    hits = []
    for rel in ("app/routers/sync.py", "app/api.py"):
        if (ctx.root / rel).exists() and "sync_batch" in ctx.read(rel):
            hits.append(rel)
    return hits


def analyze(ctx: Context) -> dict:
    source = ""
    files = _find_entity_files(ctx)
    for rel in files:
        source += ctx.read(rel) + "\n"

    entities = [e for e in KNOWN_ENTITIES if re.search(rf'entity\s*(?:==|!=)\s*"{e}"', source)]

    conflicts = sorted({m.group(1) for m in CONFLICT_RE.finditer(source)})

    models_src = ctx.read("app/models.py")
    sync_entities = []
    for table in ("Remision", "MuestraCampo"):
        block = models_src.split(f"class {table}(")[1].split("\n\n")[0] if f"class {table}(" in models_src else ""
        sync_entities.append({"class": table, "fields": [f for f in SYNC_FIELDS if f in block]})

    sync_op_fields = [f for f in SYNC_FIELDS if f in models_src]
    idempotency = bool(re.search(r"device_id.*op_id.*unique", models_src, re.I)) or "sync_device_op_uk" in models_src

    return {
        "entity_files": files,
        "entities": entities,
        "conflicts": conflicts,
        "sync_entities": sync_entities,
        "sync_op_fields": sync_op_fields,
        "idempotency": idempotency,
    }


def render(data: dict) -> str:
    lines = ["## Sync offline", ""]
    lines.append(f"Handler en: `{'`, `'.join(data['entity_files']) or 'no detectado'}`")
    lines.append("")
    lines.append("### Entidades sincronizables en el dispatcher")
    lines.append("")
    lines.append(f"{', '.join(f'`{e}`' for e in data['entities']) or '—'}")
    lines.append("")
    lines.append("### Campos de sincronización en el modelo")
    lines.append("")
    lines.append("| Entidad | Campos |")
    lines.append("|---|---|")
    for entity in data["sync_entities"]:
        lines.append(f"| `{entity['class']}` | {', '.join(f'`{f}`' for f in entity['fields']) or '—'} |")
    lines.append("")
    lines.append(f"Idempotencia por `SyncOperation` (device_id + op_id UNIQUE): **{'sí' if data['idempotency'] else 'no'}**")
    lines.append("")
    lines.append("### Tipos de conflicto")
    lines.append("")
    for conflict in data["conflicts"]:
        lines.append(f"- `{conflict}`")
    lines.append("")
    return "\n".join(lines)