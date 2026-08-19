"""Inventario de entidades, enums, columnas, relaciones e índices del modelo."""

from __future__ import annotations

import ast
from collections import Counter

from .base import Context

NAME = "models"
LABEL = "Modelo de datos"

MODEL_FILES = ["app/models.py"]
INDEX_HINT = "Index("


def _parse_column(node: ast.stmt) -> dict | None:
    targets = [t for t in node.targets] if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
    if not targets:
        return None
    target = targets[0]
    if not isinstance(target, ast.Name):
        return None
    name = target.id
    if name.startswith("__"):
        return None
    value = node.value if isinstance(node, ast.Assign) else node.annotation
    if value is None:
        return None
    call_name = ""
    if isinstance(value, ast.Call):
        call_name = value.func.id if isinstance(value.func, ast.Name) else ""
    rel = _is_relationship(value)
    kind = "relacion" if rel else "columna" if call_name in {"mapped_column", "Column"} else "campo"
    return {"name": name, "kind": kind, "line": node.lineno}


def _is_relationship(value: ast.expr | None) -> bool:
    if not isinstance(value, ast.Call):
        return False
    func = value.func
    return isinstance(func, ast.Name) and func.id == "relationship"


def _parse_table(node: ast.ClassDef) -> dict:
    tablename = None
    columns: list[dict] = []
    table_args = False
    for child in node.body:
        if isinstance(child, (ast.Assign, ast.AnnAssign)):
            parsed = _parse_column(child)
            if parsed:
                if parsed["name"] == "__tablename__":
                    tablename = ast.literal_eval(child.value) if isinstance(child, ast.Assign) and isinstance(child.value, ast.Constant) else None
                    continue
                columns.append(parsed)
            elif isinstance(child, ast.Assign):
                targets = [t.id for t in child.targets if isinstance(t, ast.Name)]
                if "__tablename__" in targets:
                    tablename = ast.literal_eval(child.value) if isinstance(child.value, ast.Constant) else None
                if "__table_args__" in targets:
                    table_args = True
    return {
        "class": node.name,
        "tablename": tablename,
        "columns": len(columns),
        "relationships": sum(1 for c in columns if c["kind"] == "relacion"),
        "table_args": table_args,
        "line": node.lineno,
    }


def analyze(ctx: Context) -> dict:
    enums: list[dict] = []
    tables: list[dict] = []
    indexes: list[str] = []
    for rel in MODEL_FILES:
        source = ctx.read(rel)
        if not source:
            continue
        tree = ast.parse(source)
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [ast.unparse(b) for b in node.bases]
            if any("Enum" in b for b in bases):
                values = [
                    n.targets[0].id
                    for n in node.body
                    if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and not n.targets[0].id.startswith("_")
                ]
                enums.append({"name": node.name, "values": values, "line": node.lineno})
            elif any("Base" in b for b in bases):
                tables.append(_parse_table(node))
        for node in ast.walk(tree):
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                call = node.value
                if isinstance(call.func, ast.Name) and call.func.id == "Index" and call.args:
                    try:
                        indexes.append(ast.literal_eval(call.args[0]))
                    except (ValueError, TypeError):
                        pass

    role_columns = Counter()
    for table in tables:
        for col in _table_role_fields(table):
            role_columns[col] += 1
    return {"enums": enums, "tables": tables, "indexes": indexes, "role_columns": dict(role_columns)}


def _table_role_fields(table: dict) -> list[str]:
    return ["sync"] if "sync" in table.get("class", "").lower() else []


def render(data: dict) -> str:
    lines = ["## Modelo de datos", ""]
    lines.append(f"Tablas: **{len(data['tables'])}** | Enums: **{len(data['enums'])}** | Índices: **{len(data['indexes'])}**")
    lines.append("")
    lines.append("### Tablas")
    lines.append("")
    lines.append("| Clase | Tabla | Columnas | Relaciones | Constraints |")
    lines.append("|---|---|---|---|---|")
    for table in data["tables"]:
        lines.append(
            f"| `{table['class']}` | `{table['tablename']}` | {table['columns']} | {table['relationships']} | {'sí' if table['table_args'] else 'no'} |"
        )
    lines.append("")
    lines.append("### Enums")
    lines.append("")
    for enum in data["enums"]:
        lines.append(f"- **`{enum['name']}`**: `{'`, `'.join(enum['values'])}`")
    lines.append("")
    lines.append("### Índices globales")
    lines.append("")
    for index in data["indexes"]:
        lines.append(f"- `{index}`")
    lines.append("")
    return "\n".join(lines)