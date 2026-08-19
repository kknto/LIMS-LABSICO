"""Inventario de pruebas backend y UI, con mapeo a endpoints cubiertos."""

from __future__ import annotations

import ast
import re

from .base import Context

NAME = "tests"
LABEL = "Pruebas"

CLIENT_CALL_RE = re.compile(r"\b(?:client|test_client)\.(get|post|patch|put|delete)\(\s*[\"']([^\"']+)")
PLAYWRIGHT_TEST_RE = re.compile(r"\btest\s*\(\s*[\"']([^\"']+)")


def _api_calls(node: ast.AST) -> list[str]:
    calls = []
    for call in ast.walk(node):
        if not isinstance(call, ast.Call):
            continue
        func = call.func
        if isinstance(func, ast.Attribute) and func.attr in {"get", "post", "patch", "put", "delete"} and call.args:
            value = func.value
            if isinstance(value, ast.Name) and value.id in {"client", "test_client"}:
                try:
                    calls.append(f"{func.attr.upper()} {ast.literal_eval(call.args[0])}")
                except (ValueError, TypeError):
                    pass
    return sorted(set(calls))


def analyze(ctx: Context) -> dict:
    backend = []
    for rel in sorted(ctx.tracked_files()):
        if not rel.startswith("tests/") or not rel.endswith(".py"):
            continue
        source = ctx.read(rel)
        if not source:
            continue
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                backend.append(
                    {
                        "file": rel,
                        "name": node.name,
                        "calls": _api_calls(node),
                        "line": node.lineno,
                    }
                )

    ui = []
    for rel in sorted(ctx.tracked_files()):
        if rel.startswith("tests/") and rel.endswith(".spec.js"):
            source = ctx.read(rel)
            for m in PLAYWRIGHT_TEST_RE.finditer(source):
                ui.append({"file": rel, "name": m.group(1)})
    return {"backend": backend, "ui": ui}


def render(data: dict) -> str:
    lines = ["## Pruebas", ""]
    lines.append(f"Tests backend: **{len(data['backend'])}** | Tests UI (Playwright): **{len(data['ui'])}**")
    lines.append("")
    lines.append("### Backend")
    lines.append("")
    lines.append("| Test | Archivo | Endpoints cubiertos |")
    lines.append("|---|---|---|")
    for test in data["backend"]:
        calls = "; ".join(test["calls"]) or "—"
        lines.append(f"| `{test['name']}` | `{test['file']}` | `{calls}` |")
    lines.append("")
    lines.append("### UI")
    lines.append("")
    for test in data["ui"]:
        lines.append(f"- `{test['name']}` (`{test['file']}`)")
    lines.append("")
    return "\n".join(lines)