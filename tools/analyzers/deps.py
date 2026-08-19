"""Dependencias de Python y npm más grafo de imports entre módulos del repo."""

from __future__ import annotations

import ast
import json
import re

from .base import Context

NAME = "deps"
LABEL = "Dependencias"

PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|\bimport\s+([\w.]+))", re.M)


def _parse_requirements(ctx: Context) -> list[str]:
    source = ctx.read("requirements.txt")
    out = []
    for line in source.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line)
    return out


def _parse_package_json(ctx: Context) -> dict:
    try:
        data = json.loads(ctx.read("package.json"))
    except (ValueError, OSError):
        return {}
    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    return {"scripts": data.get("scripts", {}), "deps": deps}


def _py_imports(ctx: Context, rel: str) -> list[str]:
    source = ctx.read(rel)
    if not source:
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module and not node.module.startswith("."):
                imports.append(node.module)
    return sorted(set(imports))


def analyze(ctx: Context) -> dict:
    requirements = _parse_requirements(ctx)
    package = _parse_package_json(ctx)

    py_files = sorted(rel for rel in ctx.tracked_files() if rel.endswith(".py"))
    py_imports: dict[str, list[str]] = {}
    for rel in py_files:
        py_imports[rel] = _py_imports(ctx, rel)

    js_files = sorted(rel for rel in ctx.tracked_files() if rel.startswith("web/") and rel.endswith(".js"))
    js_imports: dict[str, list[str]] = {}
    for rel in js_files:
        js_imports[rel] = [m.group(1) for m in re.finditer(r'import\s+.*?from\s*["\']([^"\']+)', ctx.read(rel))]

    return {
        "requirements": requirements,
        "npm": package,
        "py_imports": py_imports,
        "js_imports": js_imports,
    }


def render(data: dict) -> str:
    lines = ["## Dependencias", ""]
    lines.append("### Python (`requirements.txt`)")
    lines.append("")
    for req in data["requirements"]:
        lines.append(f"- `{req}`")
    lines.append("")
    lines.append("### Node (`package.json`)")
    lines.append("")
    for name, version in data["npm"].get("deps", {}).items():
        lines.append(f"- `{name}@{version}`")
    lines.append("")
    if data["npm"].get("scripts"):
        lines.append("| Script | Comando |")
        lines.append("|---|---|")
        for name, command in data["npm"].get("scripts", {}).items():
            lines.append(f"| `{name}` | `{command}` |")
        lines.append("")
    lines.append("### Imports Python por módulo")
    lines.append("")
    for rel, imports in data["py_imports"].items():
        if imports:
            lines.append(f"- `{rel}` → `{'`, `'.join(imports[:8])}`")
    lines.append("")
    lines.append("### Imports JS por módulo")
    lines.append("")
    for rel, imports in data["js_imports"].items():
        if imports:
            lines.append(f"- `{rel}` → `{'`, `'.join(imports[:8])}`")
    lines.append("")
    return "\n".join(lines)