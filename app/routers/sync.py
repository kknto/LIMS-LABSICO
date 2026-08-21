"""sync: endpoints del dominio sync."""

import json
import io
import os
import uuid
from datetime import date, datetime

import segno
from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import models as m
from ..database import get_db
from .deps import actor, add_sync_result
from ..services import create_cliente_catalog, create_obra_catalog, create_personal_catalog, create_remision_catalog, create_sample_from_payload, delete_cliente_catalog, delete_obra_catalog, delete_personal_catalog, delete_remision_catalog, stable_json, update_cliente_catalog, update_obra_catalog, update_personal_catalog, update_remision_catalog, validate_inventory_for_specimens

router = APIRouter()

@router.post("/sync/batches")
def sync_batch(request: Request, payload: dict, db: Session = Depends(get_db), user: m.Personal = Depends(actor), idempotency_key: str | None = Header(default=None)):
    device_id = payload.get("device_id")
    if not device_id:
        raise HTTPException(status_code=422, detail="device_id requerido")
    idempotency_key = idempotency_key or f"{device_id}:{uuid.uuid4()}"
    actor_id = user.id
    results = []
    conflicts = []
    id_map = {}
    folios = {}
    for op in payload.get("operations") or []:
        op_id = op.get("op_id")
        if not op_id:
            conflicts.append({"entity": op.get("entity"), "error": "op_id requerido"})
            continue
        previous = db.scalar(select(m.SyncOperation).where(m.SyncOperation.device_id == device_id, m.SyncOperation.op_id == op_id))
        if previous:
            result = json.loads(previous.result_json)
            results.append(result)
            if previous.local_id and previous.server_id:
                id_map[previous.local_id] = previous.server_id
            continue
        entity = op.get("entity")
        action = op.get("action")
        data = op.get("data") or {}
        data["local_id"] = op.get("local_id") or data.get("local_id")

        if entity == "clientes":
            try:
                if action in {"create", "upsert"}:
                    cliente = create_cliente_catalog(db, data, actor_id)
                    result = {"op_id": op_id, "entity": "clientes", "local_id": data.get("local_id"), "server_id": cliente.id, "status": "synced"}
                elif action == "update":
                    cliente = db.get(m.Cliente, data.get("id"))
                    if not cliente:
                        raise HTTPException(status_code=404, detail="Cliente no encontrado")
                    update_cliente_catalog(db, cliente, data, actor_id)
                    result = {"op_id": op_id, "entity": "clientes", "local_id": data.get("local_id"), "server_id": cliente.id, "status": "synced"}
                elif action == "delete_logical":
                    cliente = db.get(m.Cliente, data.get("id"))
                    if not cliente:
                        raise HTTPException(status_code=404, detail="Cliente no encontrado")
                    delete_cliente_catalog(db, cliente, actor_id, data.get("reason"))
                    result = {"op_id": op_id, "entity": "clientes", "local_id": data.get("local_id"), "server_id": cliente.id, "status": "synced"}
                else:
                    conflicts.append({"op_id": op_id, "entity": entity, "error": "Operacion no soportada en catalogo"})
                    continue
                add_sync_result(db, idempotency_key, device_id, op, result["server_id"], result)
                results.append(result)
                if data.get("local_id"):
                    id_map[data["local_id"]] = result["server_id"]
                continue
            except HTTPException as exc:
                conflicts.append({"op_id": op_id, "entity": entity, "local_id": data.get("local_id"), "error": exc.detail})
                continue

        if entity == "obras":
            try:
                cliente_id = data.get("cliente_id") or id_map.get(data.get("cliente_local_id"))
                if not cliente_id and data.get("cliente_local_id"):
                    previous_cliente = db.scalar(
                        select(m.SyncOperation).where(
                            m.SyncOperation.device_id == device_id,
                            m.SyncOperation.entity == "clientes",
                            m.SyncOperation.local_id == data["cliente_local_id"],
                            m.SyncOperation.server_id.is_not(None),
                        )
                    )
                    cliente_id = previous_cliente.server_id if previous_cliente else None
                cliente = db.get(m.Cliente, cliente_id) if cliente_id else None
                if not cliente or not cliente.is_active:
                    raise HTTPException(status_code=422, detail="Cliente de obra no encontrado")
                if action in {"create", "upsert"}:
                    obra = create_obra_catalog(db, cliente, data, actor_id)
                    result = {"op_id": op_id, "entity": "obras", "local_id": data.get("local_id"), "server_id": obra.id, "status": "synced"}
                elif action == "update":
                    obra = db.get(m.Obra, data.get("id"))
                    if not obra:
                        raise HTTPException(status_code=404, detail="Obra no encontrada")
                    update_obra_catalog(db, obra, data, actor_id)
                    result = {"op_id": op_id, "entity": "obras", "local_id": data.get("local_id"), "server_id": obra.id, "status": "synced"}
                elif action == "delete_logical":
                    obra = db.get(m.Obra, data.get("id"))
                    if not obra:
                        raise HTTPException(status_code=404, detail="Obra no encontrada")
                    delete_obra_catalog(db, obra, actor_id, data.get("reason"))
                    result = {"op_id": op_id, "entity": "obras", "local_id": data.get("local_id"), "server_id": obra.id, "status": "synced"}
                else:
                    conflicts.append({"op_id": op_id, "entity": entity, "error": "Operacion no soportada en catalogo"})
                    continue
                add_sync_result(db, idempotency_key, device_id, op, result["server_id"], result)
                results.append(result)
                if data.get("local_id"):
                    id_map[data["local_id"]] = result["server_id"]
                continue
            except HTTPException as exc:
                conflicts.append({"op_id": op_id, "entity": entity, "local_id": data.get("local_id"), "error": exc.detail})
                continue

        if entity == "personal":
            try:
                if action in {"create", "upsert"}:
                    person = create_personal_catalog(db, data, actor_id)
                    result = {"op_id": op_id, "entity": "personal", "local_id": data.get("local_id"), "server_id": person.id, "status": "synced"}
                elif action == "update":
                    person = db.get(m.Personal, data.get("id"))
                    if not person:
                        raise HTTPException(status_code=404, detail="Empleado no encontrado")
                    update_personal_catalog(db, person, data, actor_id)
                    result = {"op_id": op_id, "entity": "personal", "local_id": data.get("local_id"), "server_id": person.id, "status": "synced"}
                elif action == "delete_logical":
                    person = db.get(m.Personal, data.get("id"))
                    if not person:
                        raise HTTPException(status_code=404, detail="Empleado no encontrado")
                    delete_personal_catalog(db, person, actor_id, data.get("reason"))
                    result = {"op_id": op_id, "entity": "personal", "local_id": data.get("local_id"), "server_id": person.id, "status": "synced"}
                else:
                    conflicts.append({"op_id": op_id, "entity": entity, "error": "Operacion no soportada en catalogo"})
                    continue
                add_sync_result(db, idempotency_key, device_id, op, result["server_id"], result)
                results.append(result)
                if data.get("local_id"):
                    id_map[data["local_id"]] = result["server_id"]
                continue
            except HTTPException as exc:
                conflicts.append({"op_id": op_id, "entity": entity, "local_id": data.get("local_id"), "error": exc.detail})
                continue

        if entity == "remisiones":
            try:
                if data.get("cliente_local_id") and not data.get("cliente_id"):
                    data["cliente_id"] = id_map.get(data["cliente_local_id"])
                    if not data["cliente_id"]:
                        previous_cliente = db.scalar(
                            select(m.SyncOperation).where(
                                m.SyncOperation.device_id == device_id,
                                m.SyncOperation.entity == "clientes",
                                m.SyncOperation.local_id == data["cliente_local_id"],
                                m.SyncOperation.server_id.is_not(None),
                            )
                        )
                        data["cliente_id"] = previous_cliente.server_id if previous_cliente else None
                if data.get("obra_local_id") and not data.get("obra_id"):
                    data["obra_id"] = id_map.get(data["obra_local_id"])
                    if not data["obra_id"]:
                        previous_obra = db.scalar(
                            select(m.SyncOperation).where(
                                m.SyncOperation.device_id == device_id,
                                m.SyncOperation.entity == "obras",
                                m.SyncOperation.local_id == data["obra_local_id"],
                                m.SyncOperation.server_id.is_not(None),
                            )
                        )
                        data["obra_id"] = previous_obra.server_id if previous_obra else None
                if action in {"create", "upsert"}:
                    remision = create_remision_catalog(db, data, actor_id, device_id)
                    result = {"op_id": op_id, "entity": "remisiones", "local_id": data.get("local_id"), "server_id": remision.id, "folio_interno": remision.folio_interno, "status": "synced"}
                elif action == "update":
                    remision = db.get(m.Remision, data.get("id"))
                    if not remision:
                        raise HTTPException(status_code=404, detail="Remision no encontrada")
                    update_remision_catalog(db, remision, data, actor_id, device_id)
                    result = {"op_id": op_id, "entity": "remisiones", "local_id": data.get("local_id"), "server_id": remision.id, "folio_interno": remision.folio_interno, "status": "synced"}
                elif action == "delete_logical":
                    remision = db.get(m.Remision, data.get("id"))
                    if not remision:
                        raise HTTPException(status_code=404, detail="Remision no encontrada")
                    delete_remision_catalog(db, remision, actor_id, data.get("reason"))
                    result = {"op_id": op_id, "entity": "remisiones", "local_id": data.get("local_id"), "server_id": remision.id, "folio_interno": remision.folio_interno, "status": "synced"}
                else:
                    conflicts.append({"op_id": op_id, "entity": entity, "error": "Operacion no soportada en catalogo"})
                    continue
                add_sync_result(db, idempotency_key, device_id, op, result["server_id"], result)
                results.append(result)
                if data.get("local_id"):
                    id_map[data["local_id"]] = result["server_id"]
                continue
            except HTTPException as exc:
                detail = exc.detail
                if isinstance(detail, dict) and detail.get("existing_id"):
                    existing = db.get(m.Remision, detail["existing_id"])
                    if existing:
                        result = {"op_id": op_id, "entity": entity, "local_id": data.get("local_id"), "server_id": existing.id, "folio_interno": existing.folio_interno, "status": "reused"}
                        add_sync_result(db, idempotency_key, device_id, op, existing.id, result)
                        results.append(result)
                        if data.get("local_id"):
                            id_map[data["local_id"]] = existing.id
                        continue
                conflicts.append({"op_id": op_id, "entity": entity, "local_id": data.get("local_id"), "error": detail if isinstance(detail, str) else detail.get("error", "conflicto_catalogo")})
                continue

        if entity != "muestras_campo" or action not in {"upsert", "create"}:
            conflicts.append({"op_id": op_id, "error": "Operacion no soportada en MVP"})
            continue
        if data.get("remision_local_id") and not data.get("remision_id"):
            data["remision_id"] = id_map.get(data["remision_local_id"])
            if not data["remision_id"]:
                previous_remision = db.scalar(
                    select(m.SyncOperation).where(
                        m.SyncOperation.device_id == device_id,
                        m.SyncOperation.entity == "remisiones",
                        m.SyncOperation.local_id == data["remision_local_id"],
                        m.SyncOperation.server_id.is_not(None),
                    )
                )
                data["remision_id"] = previous_remision.server_id if previous_remision else None
        existing = None
        if data.get("local_id"):
            existing = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.origen_dispositivo_id == device_id, m.MuestraCampo.client_local_id == data["local_id"]))
        if existing and op.get("base_version") and int(op["base_version"]) != existing.sync_version:
            conflicts.append({"op_id": op_id, "local_id": data.get("local_id"), "server_id": existing.id, "error": "conflicto_sync", "server_version": existing.sync_version})
            continue
        inventory_conflicts = validate_inventory_for_specimens(db, data.get("especimenes") or [])
        if inventory_conflicts:
            conflicts.append({"op_id": op_id, "local_id": data.get("local_id"), "error": "conflicto_inventario", "conflicts": inventory_conflicts})
            continue
        muestra = create_sample_from_payload(db, data, device_id, actor_id)
        result = {"op_id": op_id, "entity": "muestras_campo", "local_id": data.get("local_id"), "server_id": muestra.id, "folio": muestra.folio, "codigo_muestra": muestra.codigo_muestra, "status": "synced"}
        db.add(
            m.SyncOperation(
                idempotency_key=idempotency_key,
                device_id=device_id,
                op_id=op_id,
                entity="muestras_campo",
                action=action,
                local_id=data.get("local_id"),
                server_id=muestra.id,
                result_json=stable_json(result),
            )
        )
        results.append(result)
        if data.get("local_id"):
            id_map[data["local_id"]] = muestra.id
        folios[muestra.id] = muestra.folio
    db.commit()
    return {"processed": True, "server_cursor": str(uuid.uuid4()), "id_map": id_map, "folios": folios, "conflicts": conflicts, "results": results, "server_changes": []}
