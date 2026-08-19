"""Escaneo de marcadores TODO/FIXME/HACK/XXX en el código."""

from __future__ import annotations

import re

from .base import MARKERS, Context

NAME = "todos"
LABEL = "Deuda técnica pendiente"

PATTERN = re.compile(r"\b(" + "|".join(MARKERS) + r")\b")


def analyze(ctx: Context) -> dict:
    hits = []
    for rel in sorted(ctx.tracked_files()):
        for index, line in enumerate(ctx.readlines(rel), 1):
            match = PATTERN.search(line)
            if match:
                hits.append(
                    {
                        "file": rel,
                        "line": index,
                        "tag": match.group(1),
                        "text": line.strip(),
                    }
                )
    return {"hits": hits}


def render(data: dict) -> str:
    lines = ["## Deuda técnica pendiente", ""]
    lines.append(f"Marcadores encontrados: **{len(data['hits'])}**")
    lines.append("")
    if not data["hits"]:
        lines.append("Sin marcadores pendientes.")
        lines.append("")
        return "\n".join(lines)
    lines.append("| Archivo | Línea | Marca | Texto |")
    lines.append("|---|---|---|---|")
    for hit in data["hits"]:
        lines.append(f"| `{hit['file']}` | {hit['line']} | `{hit['tag']}` | `{hit['text']}` |")
    lines.append("")
    return "\n".join(lines)