"""Chequeos de consistencia: imports rotos en JS, duplicados en Python y stubs sospechosos."""

from __future__ import annotations

import ast
import re
from collections import Counter

from .base import Context

NAME = "lint"
LABEL = "Chequeos de consistencia"

EXPORT_RE = re.compile(r"^export\s+(?:async\s+)?(?:function|const)\s+([$_\w]+)", re.M)
JS_IMPORT_RE = re.compile(r'import\s*\{([^}]+)\}\s*from\s*["\']\./([^"\']+)["\']', re.M)
REEXPORT_RE = re.compile(r"^export\s*\{[^}]+\}\s*from\s*", re.M)


def _js_js_modules(ctx: Context) -> list[str]:
    return sorted(rel for rel in ctx.tracked_files() if rel.startswith("web/js/") and rel.endswith(".js"))


def analyze(ctx: Context) -> dict:
    findings: list[dict] = []

    js_modules = _js_js_modules(ctx)
    js_exports = {}
    for rel in js_modules:
        js_exports[rel] = set(EXPORT_RE.findall(ctx.read(rel)))

    for rel in js_modules:
        source = ctx.read(rel)
        lines = len(source.splitlines())
        for match in JS_IMPORT_RE.finditer(source):
            names = [name.strip() for name in match.group(1).split(",")]
            target_name = match.group(2).removesuffix(".js")
            target = rel.rsplit("/", 1)[0] + "/" + target_name + ".js"
            if target not in js_exports:
                findings.append({"file": rel, "type": "import_inexistente", "detail": f"importa de `{target_name}` que no existe"})
                continue
            for name in names:
                if name not in js_exports[target]:
                    findings.append({"file": rel, "type": "simbolo_inexistente", "detail": f"importa `{name}` que `{target_name}` no exporta"})

        is_reexport_only = bool(REEXPORT_RE.search(source))
        if 1 < lines < 20 and is_reexport_only:
            findings.append({"file": rel, "type": "stub", "detail": f"archivo de {lines} líneas que solo re-exporta (posible indirección innecesaria)"})

    for rel in sorted(ctx.tracked_files()):
        if not rel.endswith(".py"):
            continue
        source = ctx.read(rel)
        if not source:
            continue
        try:
            tree = ast.parse(source)
        except SyntaxError:
            findings.append({"file": rel, "type": "syntax_error", "detail": "no se pudo parsear"})
            continue
        counts = Counter()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    counts[alias.name] += 1
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    counts[alias.name.split(".")[0]] += 1
        for name, count in counts.items():
            if count > 1:
                findings.append({"file": rel, "type": "import_duplicado", "detail": f"`{name}` importado {count} veces"})

    return {"findings": findings}


def render(data: dict) -> str:
    lines = ["## Chequeos de consistencia", ""]
    lines.append(f"Hallazgos: **{len(data['findings'])}**")
    lines.append("")
    if not data["findings"]:
        lines.append("Sin hallazgos.")
        lines.append("")
        return "\n".join(lines)
    lines.append("| Archivo | Tipo | Detalle |")
    lines.append("|---|---|---|")
    for finding in data["findings"]:
        lines.append(f"| `{finding['file']}` | `{finding['type']}` | {finding['detail']} |")
    lines.append("")
    return "\n".join(lines)