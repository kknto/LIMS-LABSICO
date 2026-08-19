"""Inventario de endpoints REST: método, ruta, función, rol y uso de auditoría."""

from __future__ import annotations

import ast

from .base import Context, python_files

NAME = "routes"
LABEL = "API REST"

ROUTER_DIR = "app/routers"
LEGACY_API = "app/api.py"
METHODS = {"get", "post", "patch", "put", "delete"}


def _route_files(ctx: Context) -> list[str]:
    files = python_files(ctx, ROUTER_DIR)
    if files:
        return files
    return [LEGACY_API] if (ctx.root / LEGACY_API).exists() else []


def _role_of(node: ast.AST) -> str:
    for call in ast.walk(node):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "require_role" and call.args:
            for arg in call.args:
                if isinstance(arg, ast.Set):
                    roles = []
                    for elt in arg.elts:
                        if isinstance(elt, ast.Attribute):
                            roles.append(elt.attr)
                    if roles:
                        return ", ".join(sorted(roles))
    return "publico"


def _uses(node: ast.AST, name: str) -> bool:
    for call in ast.walk(node):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == name:
            return True
    return False


def analyze(ctx: Context) -> dict:
    routes = []
    for rel in _route_files(ctx):
        source = ctx.read(rel)
        if not source:
            continue
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for deco in node.decorator_list:
                if not isinstance(deco, ast.Call):
                    continue
                func = deco.func
                if isinstance(func, ast.Attribute) and func.attr in METHODS and getattr(func.value, "id", "") == "router":
                    path = ""
                    if deco.args:
                        try:
                            path = ast.literal_eval(deco.args[0])
                        except (ValueError, TypeError):
                            path = ""
                    routes.append(
                        {
                            "method": func.attr.upper(),
                            "path": path,
                            "func": node.name,
                            "file": rel,
                            "role": _role_of(node),
                            "audit": _uses(node, "create_audit"),
                            "sync": _uses(node, "add_sync_result"),
                        }
                    )
    routes.sort(key=lambda r: (r["path"], r["method"]))
    return {"routes": routes, "files": _route_files(ctx)}


def render(data: dict) -> str:
    lines = ["## API REST", ""]
    lines.append(f"Endpoints: **{len(data['routes'])}** (rutas en `{'`, `'.join(data['files'])}`)")
    lines.append("")
    lines.append("| Método | Ruta | Función | Rol | Auditoría | Sync |")
    lines.append("|---|---|---|---|---|---|")
    for route in data["routes"]:
        lines.append(
            f"| `{route['method']}` | `{route['path']}` | `{route['func']}` | {route['role']} | {'sí' if route['audit'] else ''} | {'sí' if route['sync'] else ''} |"
        )
    lines.append("")
    return "\n".join(lines)