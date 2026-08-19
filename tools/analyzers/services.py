"""Inventario de funciones de negocio por módulo de servicios."""

from __future__ import annotations

import ast

from .base import Context, python_files

NAME = "services"
LABEL = "Lógica de negocio"

SERVICE_DIR = "app/services"
LEGACY = "app/services.py"


def _service_files(ctx: Context) -> list[str]:
    files = python_files(ctx, SERVICE_DIR)
    if files:
        return files
    return [LEGACY] if (ctx.root / LEGACY).exists() else []


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = []
    for arg in node.args.args + node.args.kwonlyargs:
        args.append(arg.arg)
    if node.args.vararg:
        args.append(f"*{node.args.vararg.arg}")
    if node.args.kwarg:
        args.append(f"**{node.args.kwarg.arg}")
    return ", ".join(args)


def analyze(ctx: Context) -> dict:
    modules = []
    for rel in _service_files(ctx):
        source = ctx.read(rel)
        if not source:
            continue
        tree = ast.parse(source)
        funcs = []
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("_"):
                continue
            doc = ast.get_docstring(node) or ""
            first = doc.strip().splitlines()[0] if doc.strip() else ""
            funcs.append({"name": node.name, "args": _signature(node), "doc": first, "line": node.lineno})
        modules.append({"file": rel, "functions": funcs, "total": len(funcs)})
    return {"modules": modules}


def render(data: dict) -> str:
    lines = ["## Lógica de negocio", ""]
    total = sum(m["total"] for m in data["modules"])
    lines.append(f"Funciones públicas: **{total}**")
    lines.append("")
    for module in data["modules"]:
        lines.append(f"### `{module['file']}` ({module['total']} funciones)")
        lines.append("")
        if module["functions"]:
            lines.append("| Función | Argumentos | Descripción |")
            lines.append("|---|---|---|")
            for fn in module["functions"]:
                lines.append(f"| `{fn['name']}` | `{fn['args']}` | {fn['doc']} |")
            lines.append("")
    return "\n".join(lines)