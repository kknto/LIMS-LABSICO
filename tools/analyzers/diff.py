"""Compara el estado actual del proyecto contra el índice cacheado."""

from __future__ import annotations

from .base import Context

NAME = "diff"
LABEL = "Cambios desde el último análisis"


def analyze(ctx: Context) -> dict:
    previous = ctx.index.get("files", {})
    current = ctx.tracked_files()
    added = []
    changed = []
    for rel in sorted(current):
        current_hash = ctx.hash_of(rel)
        if rel not in previous:
            added.append(rel)
        elif previous[rel].get("hash") != current_hash:
            changed.append(rel)
    removed = sorted(rel for rel in previous if rel not in current)
    return {
        "added": added,
        "changed": changed,
        "removed": removed,
        "last_generated": ctx.index.get("generated_at"),
    }


def render(data: dict) -> str:
    lines = ["## Cambios desde el último análisis", ""]
    lines.append(f"Último índice: **{data['last_generated'] or 'nunca generado'}**")
    lines.append("")
    if not any([data["added"], data["changed"], data["removed"]]):
        lines.append("Sin cambios detectados.")
        lines.append("")
        return "\n".join(lines)
    if data["added"]:
        lines.append("### Agregados")
        lines.append("")
        for rel in data["added"]:
            lines.append(f"- `{rel}`")
        lines.append("")
    if data["changed"]:
        lines.append("### Modificados")
        lines.append("")
        for rel in data["changed"]:
            lines.append(f"- `{rel}`")
        lines.append("")
    if data["removed"]:
        lines.append("### Eliminados")
        lines.append("")
        for rel in data["removed"]:
            lines.append(f"- `{rel}`")
        lines.append("")
    return "\n".join(lines)