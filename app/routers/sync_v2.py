import hashlib
import json
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..database import get_db
from ..schemas.sync import SyncBatchIn
from ..services import (
    create_cliente_catalog,
    create_obra_catalog,
    create_personal_catalog,
    create_remision_catalog,
    create_sample_from_payload,
    delete_cliente_catalog,
    delete_obra_catalog,
    delete_personal_catalog,
    delete_remision_catalog,
    stable_json,
    update_cliente_catalog,
    update_obra_catalog,
    update_personal_catalog,
    update_remision_catalog,
)
from .deps import actor

router = APIRouter()
FIELD_ROLES = {m.PersonalRol.administrador, m.PersonalRol.jefatura_laboratorio, m.PersonalRol.laboratorista_campo, m.PersonalRol.tecnico_laboratorio}


def _error(op: dict, code: str, detail, *, status: str = "conflict") -> dict:
    item = {"op_id": op.get("op_id"), "entity": op.get("entity"), "local_id": op.get("local_id"), "status": status, "error": code, "detail": detail}
    if isinstance(detail, dict) and "conflicts" in detail:
        item["conflicts"] = detail["conflicts"]
    return item


def _payload_hash(op: dict) -> str:
    return hashlib.sha256(stable_json(op).encode("utf-8")).hexdigest()


def _resolved_id(db: Session, device_id: str, entity: str, local_id: str | None, id_map: dict) -> str | None:
    if not local_id:
        return None
    if local_id in id_map:
        return id_map[local_id]
    previous = db.scalar(select(m.SyncOperation).where(m.SyncOperation.device_id == device_id, m.SyncOperation.entity == entity, m.SyncOperation.local_id == local_id, m.SyncOperation.server_id.is_not(None)).order_by(m.SyncOperation.created_at.desc()))
    return previous.server_id if previous else None


def _check_personal_permission(user: m.Personal, action: str, data: dict) -> dict:
    if user.rol == m.PersonalRol.administrador:
        return data
    if action not in {"create", "upsert"} or user.rol not in FIELD_ROLES:
        raise HTTPException(status_code=403, detail="Solo administración puede editar o dar de baja personal")
    if data.get("rol") not in {None, m.PersonalRol.residente_obra.value} or data.get("password"):
        raise HTTPException(status_code=403, detail="Solo administración puede asignar roles o credenciales")
    return {**data, "rol": m.PersonalRol.residente_obra.value}


def _process(db: Session, user: m.Personal, device_id: str, op: dict, id_map: dict):
    entity, action = op["entity"], op["action"]
    data = {**(op.get("data") or {}), "local_id": op.get("local_id") or (op.get("data") or {}).get("local_id")}
    create_actions = {"create", "upsert"}
    if entity in {"clientes", "obras", "remisiones", "muestras_campo"} and user.rol not in FIELD_ROLES:
        raise HTTPException(status_code=403, detail="Rol sin permiso para sincronizar esta operación")
    if entity == "clientes":
        if action in create_actions:
            row = create_cliente_catalog(db, data, user.id)
        else:
            row = db.get(m.Cliente, data.get("id"))
            if not row: raise HTTPException(status_code=404, detail="Cliente no encontrado")
            row = update_cliente_catalog(db, row, data, user.id) if action == "update" else delete_cliente_catalog(db, row, user.id, data.get("reason"))
    elif entity == "obras":
        client_id = data.get("cliente_id") or _resolved_id(db, device_id, "clientes", data.get("cliente_local_id"), id_map)
        client = db.get(m.Cliente, client_id) if client_id else None
        if action in create_actions:
            if not client or not client.is_active: raise HTTPException(status_code=422, detail="Cliente de obra no encontrado")
            row = create_obra_catalog(db, client, data, user.id)
        else:
            row = db.get(m.Obra, data.get("id"))
            if not row: raise HTTPException(status_code=404, detail="Obra no encontrada")
            row = update_obra_catalog(db, row, data, user.id) if action == "update" else delete_obra_catalog(db, row, user.id, data.get("reason"))
    elif entity == "personal":
        data = _check_personal_permission(user, action, data)
        if action in create_actions:
            row = create_personal_catalog(db, data, user.id)
        else:
            row = db.get(m.Personal, data.get("id"))
            if not row: raise HTTPException(status_code=404, detail="Empleado no encontrado")
            row = update_personal_catalog(db, row, data, user.id) if action == "update" else delete_personal_catalog(db, row, user.id, data.get("reason"))
    elif entity == "remisiones":
        data["cliente_id"] = data.get("cliente_id") or _resolved_id(db, device_id, "clientes", data.get("cliente_local_id"), id_map)
        data["obra_id"] = data.get("obra_id") or _resolved_id(db, device_id, "obras", data.get("obra_local_id"), id_map)
        if action in create_actions:
            row = create_remision_catalog(db, data, user.id, device_id)
        else:
            row = db.get(m.Remision, data.get("id"))
            if not row: raise HTTPException(status_code=404, detail="Remisión no encontrada")
            row = update_remision_catalog(db, row, data, user.id, device_id) if action == "update" else delete_remision_catalog(db, row, user.id, data.get("reason"))
    else:
        if action not in create_actions: raise HTTPException(status_code=422, detail="La edición de muestras no está soportada por sincronización")
        if data.get("remision_local_id") and not data.get("remision_id"):
            data["remision_id"] = _resolved_id(db, device_id, "remisiones", data["remision_local_id"], id_map)
        existing = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.origen_dispositivo_id == device_id, m.MuestraCampo.client_local_id == data.get("local_id"))) if data.get("local_id") else None
        if existing and op.get("base_version") and op["base_version"] != existing.sync_version:
            raise HTTPException(status_code=409, detail={"error": "conflicto_sync", "server_version": existing.sync_version})
        row = create_sample_from_payload(db, data, device_id, user.id)
    return row


@router.post("/sync/batches")
def sync_batch(payload: SyncBatchIn, db: Session = Depends(get_db), user: m.Personal = Depends(actor), idempotency_key: str | None = Header(default=None)):
    body = payload.model_dump()
    device_id = body["device_id"]
    batch_key = idempotency_key or f"{device_id}:{uuid.uuid4()}"
    results, conflicts, id_map, folios = [], [], {}, {}
    failed_locals = set()
    for op in body["operations"]:
        dependencies = [op["data"].get(key) for key in ("cliente_local_id", "obra_local_id", "remision_local_id") if op["data"].get(key)]
        blocked = next((key for key in dependencies if key in failed_locals), None)
        if blocked:
            conflicts.append(_error(op, "dependencia_fallida", f"La dependencia local {blocked} falló", status="blocked"))
            failed_locals.add(op.get("local_id"))
            continue
        digest = _payload_hash(op)
        previous = db.scalar(select(m.SyncOperation).where(m.SyncOperation.device_id == device_id, m.SyncOperation.op_id == op["op_id"]))
        if previous:
            if previous.payload_sha256 and previous.payload_sha256 != digest:
                conflicts.append(_error(op, "op_id_reutilizado", "El op_id ya fue usado con otro contenido"))
                continue
            result = json.loads(previous.result_json)
            results.append(result)
            if previous.local_id and previous.server_id: id_map[previous.local_id] = previous.server_id
            continue
        try:
            with db.begin_nested():
                row = _process(db, user, device_id, op, id_map)
                result = {"op_id": op["op_id"], "entity": op["entity"], "local_id": op.get("local_id"), "server_id": row.id, "status": "synced"}
                if hasattr(row, "folio"): result["folio"] = row.folio
                if isinstance(row, m.MuestraCampo): result["codigo_muestra"] = row.codigo_muestra
                if isinstance(row, m.Remision): result["folio_interno"] = row.folio_interno
                db.add(m.SyncOperation(idempotency_key=batch_key, device_id=device_id, op_id=op["op_id"], entity=op["entity"], action=op["action"], local_id=op.get("local_id"), server_id=row.id, result_json=stable_json(result), payload_sha256=digest))
                db.flush()
            results.append(result)
            if op.get("local_id"): id_map[op["local_id"]] = row.id
            if isinstance(row, m.MuestraCampo): folios[row.id] = row.folio
        except HTTPException as exc:
            detail = exc.detail
            if isinstance(detail, dict) and detail.get("existing_id") and op["entity"] == "remisiones":
                existing = db.get(m.Remision, detail["existing_id"])
                if existing:
                    result = {"op_id": op["op_id"], "entity": op["entity"], "local_id": op.get("local_id"), "server_id": existing.id, "folio_interno": existing.folio_interno, "status": "reused"}
                    db.add(m.SyncOperation(idempotency_key=batch_key, device_id=device_id, op_id=op["op_id"], entity=op["entity"], action=op["action"], local_id=op.get("local_id"), server_id=existing.id, result_json=stable_json(result), payload_sha256=digest))
                    results.append(result)
                    if op.get("local_id"): id_map[op["local_id"]] = existing.id
                    continue
            code = detail.get("error", "conflicto") if isinstance(detail, dict) else "operacion_rechazada"
            conflicts.append(_error(op, code, detail))
            if op.get("local_id"): failed_locals.add(op["local_id"])
        except Exception:
            conflicts.append(_error(op, "error_operacion", "No fue posible procesar la operación", status="failed"))
            if op.get("local_id"): failed_locals.add(op["local_id"])
    db.commit()
    return {"processed": True, "server_cursor": str(uuid.uuid4()), "id_map": id_map, "folios": folios, "conflicts": conflicts, "results": results, "server_changes": []}
