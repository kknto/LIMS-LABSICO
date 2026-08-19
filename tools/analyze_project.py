"""Herramienta de análisis del proyecto LIMS Concreto.

Uso:
    python tools/analyze_project.py --summary
    python tools/analyze_project.py --routes --models --sync
    python tools/analyze_project.py --diff
    python tools/analyze_project.py --all --report
    python tools/analyze_project.py --tree --json --out analisis.json

Los analizadores viven en tools/analyzers/ y se auto-descubren: para añadir uno
nuevo basta crear un módulo con NAME, analyze(ctx) y render(data).
"""

from __future__ import annotations

import argparse
import importlib
import json
import pkgutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from analyzers.base import Context  # noqa: E402

REPORT_FILES = [
    ("00-resumen.md", "resumen"),
    ("01-arquitectura.md", "structure"),
    ("02-modelo-datos.md", "models"),
    ("03-api.md", "routes"),
    ("04-sync-offline.md", "sync"),
    ("05-frontend.md", "frontend"),
    ("06-pruebas.md", "tests"),
    ("07-dependencias.md", "deps"),
    ("08-deuda-tecnica.md", "todos"),
    ("09-consistencia.md", "lint"),
]

FLAG_TO_ANALYZER = {
    "tree": "structure",
    "models": "models",
    "routes": "routes",
    "services": "services",
    "frontend": "frontend",
    "sync": "sync",
    "tests": "tests",
    "deps": "deps",
    "todos": "todos",
    "lint": "lint",
    "diff": "diff",
}

ORDER = ["structure", "models", "routes", "services", "sync", "frontend", "tests", "deps", "todos", "lint", "diff"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="analyze_project", description="Analiza el proyecto LIMS Concreto (estructura, modelo, API, sync, frontend, pruebas).")
    parser.add_argument("--tree", action="store_true", help="Árbol de directorios y métricas de estructura.")
    parser.add_argument("--models", "--schema", dest="models", action="store_true", help="Inventario de entidades, enums e índices del modelo de datos.")
    parser.add_argument("--routes", "--api", dest="routes", action="store_true", help="Tabla de endpoints REST con rol, auditoría y sync.")
    parser.add_argument("--services", action="store_true", help="Inventario de funciones de negocio por módulo.")
    parser.add_argument("--frontend", action="store_true", help="Módulos JS, claves de store y llamadas API del frontend.")
    parser.add_argument("--sync", action="store_true", help="Análisis del subsistema offline-first.")
    parser.add_argument("--tests", action="store_true", help="Inventario de pruebas backend y UI.")
    parser.add_argument("--deps", action="store_true", help="Dependencias Python/npm y grafo de imports.")
    parser.add_argument("--todos", action="store_true", help="Escaneo de TODO/FIXME/HACK/XXX.")
    parser.add_argument("--lint", action="store_true", help="Chequeos de consistencia (imports, stubs, duplicados).")
    parser.add_argument("--diff", action="store_true", help="Qué cambió desde el último análisis (usa .analysis/index.json).")
    parser.add_argument("--all", action="store_true", help="Ejecuta todos los analizadores.")
    parser.add_argument("--report", action="store_true", help="Genera el bundle Markdown completo en docs/analysis/.")
    parser.add_argument("--json", action="store_true", help="Salida en JSON (para CI o consumo programático).")
    parser.add_argument("--out", metavar="ARCHIVO", help="Escribe la salida en ARCHIVO en vez de stdout.")
    parser.add_argument("--refresh", action="store_true", help="Reconstruye .analysis/index.json desde cero.")
    parser.add_argument("--summary", action="store_true", help="Resumen global en una pasada (por defecto si no se pasa otro flag).")
    parser.add_argument("-v", "--verbose", action="store_true", help="Detalle extendido.")
    parser.add_argument("-q", "--quiet", action="store_true", help="Suprime encabezados y advertencias.")
    return parser


def discover_analyzers() -> dict[str, object]:
    package = importlib.import_module("analyzers")
    found = {}
    for info in pkgutil.iter_modules(package.__path__):
        if info.name == "base":
            continue
        module = importlib.import_module(f"analyzers.{info.name}")
        found[module.NAME] = module
    return found


def summary_render(ctx: Context, analyzers: dict[str, object]) -> str:
    structure = analyzers["structure"].analyze(ctx)
    models = analyzers["models"].analyze(ctx)
    routes = analyzers["routes"].analyze(ctx)
    tests = analyzers["tests"].analyze(ctx)
    todos = analyzers["todos"].analyze(ctx)
    services = analyzers["services"].analyze(ctx)

    lines = [
        "# Resumen del proyecto — LIMS Concreto",
        "",
        f"Generado: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
        "## Indicadores",
        "",
        f"- Archivos rastreados: **{structure['files_count']}** ({structure['total_lines']} líneas)",
        f"- Tablas: **{len(models['tables'])}** | Enums: **{len(models['enums'])}**",
        f"- Endpoints: **{len(routes['routes'])}**",
        f"- Funciones de negocio: **{sum(m['total'] for m in services['modules'])}**",
        f"- Tests backend: **{len(tests['backend'])}** | Tests UI: **{len(tests['ui'])}**",
        f"- Marcadores pendientes: **{len(todos['hits'])}**",
        "",
        "## Rutas de archivos",
        "",
    ]
    for rel in sorted(ctx.tracked_files()):
        lines.append(f"- `{rel}`")
    lines.append("")
    lines.append("## Comandos útiles")
    lines.append("")
    lines.append("```powershell")
    lines.append("python tools/analyze_project.py --tree --models --routes --sync --frontend --tests --deps --todos --lint")
    lines.append("python tools/analyze_project.py --all --report")
    lines.append("python tools/analyze_project.py --diff")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    args = build_parser().parse_args()
    options = vars(args)
    ctx = Context(ROOT, options)
    analyzers = discover_analyzers()

    if options["refresh"]:
        ctx.refresh_index()

    selected = []
    if options["all"]:
        selected = [name for name in ORDER if name in analyzers]
    else:
        for flag, name in FLAG_TO_ANALYZER.items():
            if options[flag] and name not in selected:
                selected.append(name)
        selected.sort(key=lambda n: ORDER.index(n) if n in ORDER else 99)

    render_summary = options["summary"] or (not selected and not options["report"])

    if options["report"]:
        generate_report(ctx, analyzers, include_summary=render_summary or options["summary"] or options["all"])
        if not options["quiet"]:
            print("Reporte generado en docs/analysis/")
        return

    if selected:
        data = {name: analyzers[name].analyze(ctx) for name in selected}

    if render_summary:
        output = summary_render(ctx, analyzers)
    elif selected:
        sections = [analyzers[name].render(data[name]) for name in selected]
        output = "\n".join(sections)
    else:
        output = summary_render(ctx, analyzers)

    if options["json"]:
        payload = data if selected else {"summary": summary_render(ctx, analyzers)}
        output = json.dumps(payload, indent=2, ensure_ascii=False)

    if options["out"]:
        target = Path(options["out"])
        target.parent.mkdir(parents=True, exist_ok=True) if target.parent else None
        target.write_text(output, encoding="utf-8")
        if not options["quiet"]:
            print(f"Salida escrita en {target}")
    else:
        print(output)


def generate_report(ctx: Context, analyzers: dict[str, object], include_summary: bool = True) -> None:
    report_dir = ctx.root / "docs" / "analysis"
    report_dir.mkdir(parents=True, exist_ok=True)
    for filename, analyzer_name in REPORT_FILES:
        if analyzer_name == "resumen":
            title = "Resumen del proyecto"
            body = summary_render(ctx, analyzers)
        else:
            module = analyzers[analyzer_name]
            title = module.LABEL
            body = module.render(module.analyze(ctx))
        content = _report_document(title, body)
        (report_dir / filename).write_text(content, encoding="utf-8")


def _report_document(title: str, body: str) -> str:
    header = (
        f"<!-- AUTO-GENERADO por tools/analyze_project.py. NO editar a mano. -->\n"
        f"# {title}\n\n"
        f"Generado: {datetime.now().astimezone().isoformat(timespec='seconds')}  \n"
        f"Regenerar con: `python tools/analyze_project.py --all --report`\n\n"
        "---\n\n"
    )
    return header + body


if __name__ == "__main__":
    main()