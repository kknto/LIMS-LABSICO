"""Árbol de directorios y métricas de estructura del proyecto."""

from __future__ import annotations

from collections import Counter

from .base import Context

NAME = "structure"
LABEL = "Arquitectura de archivos"


def line_count(ctx: Context, rel: str) -> int:
    path = ctx.root / rel
    if not path.exists():
        return 0
    return len(path.read_text(encoding="utf-8", errors="replace").splitlines())


def analyze(ctx: Context) -> dict:
    files = ctx.tracked_files()
    tree: dict = {}
    for rel in sorted(files):
        parts = rel.split("/")
        node = tree
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = {"file": True, "lines": line_count(ctx, rel), "rel": rel}

    by_ext = Counter()
    total_lines = 0
    for rel in files:
        name = rel.rsplit("/", 1)[-1]
        ext = name.rsplit(".", 1)[-1] if "." in name else "(sin extension)"
        by_ext[ext] += 1
        total_lines += line_count(ctx, rel)

    return {
        "tree": tree,
        "files_count": len(files),
        "total_lines": total_lines,
        "by_ext": dict(by_ext.most_common()),
    }


def render(data: dict) -> str:
    lines = [f"## Estructura", "", f"Archivos rastreados: **{data['files_count']}** | Líneas totales: **{data['total_lines']}**", ""]
    lines.append("```text")
    lines.extend(_render_tree(data["tree"], ""))
    lines.append("```")
    lines.append("")
    lines.append("### Distribución por extensión")
    lines.append("")
    lines.append("| Extensión | Archivos |")
    lines.append("|---|---|")
    for ext, count in data["by_ext"].items():
        lines.append(f"| `{ext}` | {count} |")
    lines.append("")
    return "\n".join(lines)


def _render_tree(node: dict, indent: str) -> list[str]:
    out = []
    is_dir = any(isinstance(v, dict) for v in node.values())
    entries = sorted(node.items())
    for idx, (name, value) in enumerate(entries):
        last = idx == len(entries) - 1
        prefix = "└── " if last else "├── "
        if isinstance(value, dict):
            if value.get("file"):
                out.append(f"{indent}{prefix}{name} ({value['lines']} lineas)")
                continue
            out.append(f"{indent}{prefix}{name}/")
            out.extend(_render_tree(value, indent + ("    " if last else "│   ")))
        else:
            out.append(f"{indent}{prefix}{name}")
    return out