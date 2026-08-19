"""Inventario del frontend: módulos, funciones, claves de store y llamadas a la API."""

from __future__ import annotations

import re

from .base import Context

NAME = "frontend"
LABEL = "Frontend (PWA)"

FUNC_RE = re.compile(r"^(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)", re.M)
CONST_FN_RE = re.compile(r"^(?:export\s+)?const\s+([$_\w]+)\s*=\s*(?:\(?[^)]*\)?\s*=>)", re.M)
IMPORT_RE = re.compile(r"^import\s+\{([^}]+)\}\s+from\s+[\"']([^\"']+)[\"']", re.M)
STORE_KEY_RE = re.compile(r"(?:localStorage|sessionStorage)\.(?:getItem|setItem|removeItem)\(\s*[\"']([^\"']+)[\"']", re.M)
FETCH_RE = re.compile(r"fetch\(\s*[\"'](/api/[^\"'?]+)", re.M)
API_CALL_RE = re.compile(r"(?:fetchJson|api\.(?:get|post|patch|put|delete))\s*\(\s*[\"'](/api/[^\"'?]+)", re.M)


def _js_files(ctx: Context) -> list[str]:
    return sorted(rel for rel in ctx.tracked_files() if rel.startswith("web/js/") and rel.endswith(".js"))


def _module_analysis(ctx: Context, rel: str) -> dict:
    src = ctx.read(rel)
    funcs = []
    for m in FUNC_RE.finditer(src):
        funcs.append({"name": m.group(1), "args": m.group(2).strip()})
    for m in CONST_FN_RE.finditer(src):
        funcs.append({"name": m.group(1), "args": ""})
    imports = []
    for m in IMPORT_RE.finditer(src):
        imports.append({"names": [n.strip() for n in m.group(1).split(",")], "from": m.group(2)})
    api_calls = sorted({url for url in API_CALL_RE.findall(src) if url})
    return {"file": rel, "functions": funcs, "imports": imports, "api_calls": api_calls, "lines": len(src.splitlines())}


def analyze(ctx: Context) -> dict:
    modules = [_module_analysis(ctx, rel) for rel in _js_files(ctx)]
    store_keys = sorted({key for rel in _js_files(ctx) for key in STORE_KEY_RE.findall(ctx.read(rel))})
    app_js = ctx.read("web/app.js")
    sw = ctx.read("web/sw.js")
    app_calls = sorted({url for url in API_CALL_RE.findall(app_js) if url})
    sw_cache = re.search(r"CACHE_NAME\s*=\s*[\"']([^\"']+)", sw)
    return {
        "modules": modules,
        "store_keys": store_keys,
        "app_js_calls": app_calls,
        "app_js_lines": len(app_js.splitlines()),
        "sw_cache_name": sw_cache.group(1) if sw_cache else "?",
        "sw_assets": len(re.findall(r"^\s*[\"']/", sw, re.M)),
        "html_file": "web/index.html",
    }


def render(data: dict) -> str:
    lines = ["## Frontend (PWA)", ""]
    lines.append(
        f"Módulos JS: **{len(data['modules'])}** | `app.js`: **{data['app_js_lines']}** líneas | SW cache: **{data['sw_cache_name']}** ({data['sw_assets']} assets)"
    )
    lines.append("")
    for module in data["modules"]:
        lines.append(f"### `{module['file']}` ({module['lines']} líneas)")
        lines.append("")
        if module["functions"]:
            lines.append("| Función | Argumentos |")
            lines.append("|---|---|")
            for fn in module["functions"]:
                lines.append(f"| `{fn['name']}` | `{fn['args']}` |")
            lines.append("")
        if module["imports"]:
            for imp in module["imports"]:
                lines.append(f"- importa `{', '.join(imp['names'])}` de `{imp['from']}`")
            lines.append("")
        if module["api_calls"]:
            lines.append(f"- Llamadas API: `{'`, `'.join(module['api_calls'])}`")
            lines.append("")
    lines.append("### Claves de almacenamiento local")
    lines.append("")
    for key in data["store_keys"]:
        lines.append(f"- `{key}`")
    lines.append("")
    lines.append("### Llamadas API desde app.js")
    lines.append("")
    for url in data["app_js_calls"]:
        lines.append(f"- `{url}`")
    lines.append("")
    return "\n".join(lines)