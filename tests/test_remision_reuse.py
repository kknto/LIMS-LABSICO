from sqlalchemy import select

from app import models as m
from app.database import SessionLocal


def auth(role):
    return {"X-Role": role, "X-User-Email": f"{role}@lims.local"}


def available_codes(client, mold, limit=10):
    bootstrap = client.get("/api/catalogs/bootstrap").json()
    inventory = bootstrap.get("inventario_disponible") or []
    return [item["codigo"] for item in inventory if item.get("tipo_molde_codigo") == mold][:limit]


def reuse_sample(local_id, codes, remision_local_id="rem-reuse-1"):
    return {
        "local_id": local_id,
        "estado": "cerrada_en_campo",
        "fecha_muestreo": "2026-08-18T23:30:00-05:00",
        "localizacion": "Cancun, Q. Roo",
        "elemento": f"Losa {local_id}",
        "cliente": {"razon_social": "Cliente Reuse QA"},
        "obra": {"nombre": "Obra Reuse QA", "localizacion": "Cancun"},
        "laboratorista": {"nombre": "Campo QA", "rol": "laboratorista_campo", "email": "campo.reuse@lims.local"},
        "remision": {"local_id": remision_local_id, "numero_remision": "REM-REUSE-1", "cliente_local_id": "cli-reuse-1", "obra_local_id": "obra-reuse-1"},
        "remision_local_id": remision_local_id,
        "tiempos": {
            "salida_planta": "2026-08-18T21:40:00-05:00",
            "llegada_obra": "2026-08-18T22:20:00-05:00",
            "inicio_descarga": "2026-08-18T22:35:00-05:00",
            "fin_descarga": "2026-08-18T23:55:00-05:00",
        },
        "mezcla": {
            "concretera": {"nombre": "Concretera Reuse QA"},
            "remision": "REM-REUSE-1",
            "camion": "C-7",
            "volumen_m3": 7,
            "resistencia_diseno_kg_cm2": 250,
            "tma_mm": 19,
            "revenimiento_nominal_cm": 12,
            "revenimiento_tolerancia_cm": 2.5,
            "revenimiento_obtenido_cm": 12,
            "temperatura_ambiente_c": 30,
            "temperatura_concreto_c": 29,
        },
        "especimenes": [
            {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": age, "inventario_item_codigo": code}
            for age, code in zip([7, 14, 28, 28], codes)
        ],
        "evidencias": [],
    }


def catalog_ops(remision_op_id="op-rem-reuse-1", remision_local_id="rem-reuse-1"):
    return [
        {
            "op_id": "op-cli-reuse-1",
            "entity": "clientes",
            "action": "create",
            "local_id": "cli-reuse-1",
            "data": {"local_id": "cli-reuse-1", "razon_social": "Cliente Reuse QA", "codigo": "CLI-REUSE"},
        },
        {
            "op_id": "op-obra-reuse-1",
            "entity": "obras",
            "action": "create",
            "local_id": "obra-reuse-1",
            "data": {"local_id": "obra-reuse-1", "nombre": "Obra Reuse QA", "localizacion": "Cancun", "cliente_local_id": "cli-reuse-1"},
        },
        {
            "op_id": remision_op_id,
            "entity": "remisiones",
            "action": "create",
            "local_id": remision_local_id,
            "data": {
                "local_id": remision_local_id,
                "numero_remision": "REM-REUSE-1",
                "fecha_colado": "2026-08-18T23:30:00-05:00",
                "concretera_nombre": "Concretera Reuse QA",
                "camion": "C-7",
                "volumen_m3": 7,
                "cliente_local_id": "cli-reuse-1",
                "obra_local_id": "obra-reuse-1",
            },
        },
    ]


def test_sync_reuses_remision_within_batch(client):
    codes = available_codes(client, "E-15x30", limit=8)
    assert len(codes) >= 8
    operations = catalog_ops()
    operations.append({"op_id": "op-sample-reuse-1", "entity": "muestras_campo", "action": "upsert", "local_id": "sample-reuse-1", "base_version": 1, "data": reuse_sample("sample-reuse-1", codes[:4])})
    operations.append({"op_id": "op-sample-reuse-2", "entity": "muestras_campo", "action": "upsert", "local_id": "sample-reuse-2", "base_version": 1, "data": reuse_sample("sample-reuse-2", codes[4:8])})

    response = client.post("/api/sync/batches", json={"device_id": "device-reuse-1", "client_clock": "2026-08-18T23:59:00-05:00", "operations": operations}, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-reuse-1:batch-1"})
    body = response.json()
    assert response.status_code == 200
    assert body["conflicts"] == []
    assert len(body["results"]) == 5
    assert {result["status"] for result in body["results"]} == {"synced"}
    assert body["id_map"]["rem-reuse-1"]

    remisiones = client.get("/api/remisiones").json()
    assert len(remisiones) == 1
    assert remisiones[0]["numero_remision"] == "REM-REUSE-1"

    muestras = client.get("/api/muestras").json()
    assert len(muestras) == 2
    assert {muestra["remision_id"] for muestra in muestras} == {remisiones[0]["id"]}

    with SessionLocal() as db:
        count = db.scalar(select(m.Remision).where(m.Remision.numero_remision == "REM-REUSE-1"))
        assert count is not None


def test_sync_retry_duplicate_remision_is_reused(client):
    codes = available_codes(client, "E-15x30", limit=4)
    operations = catalog_ops()
    operations.append({"op_id": "op-sample-reuse-3", "entity": "muestras_campo", "action": "upsert", "local_id": "sample-reuse-3", "base_version": 1, "data": reuse_sample("sample-reuse-3", codes[:4])})
    client.post("/api/sync/batches", json={"device_id": "device-reuse-2", "client_clock": "2026-08-18T23:59:00-05:00", "operations": operations}, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-reuse-2:batch-1"})

    retry = client.post("/api/sync/batches", json={"device_id": "device-reuse-2", "client_clock": "2026-08-18T23:59:00-05:00", "operations": [catalog_ops(remision_op_id="op-rem-reuse-retry")[2]]}, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-reuse-2:batch-retry"})
    body = retry.json()
    assert retry.status_code == 200
    assert body["conflicts"] == []
    assert len(body["results"]) == 1
    assert body["results"][0]["status"] == "reused"
    assert body["results"][0]["server_id"] == body["id_map"]["rem-reuse-1"]

    assert len(client.get("/api/remisiones").json()) == 1


def test_duplicate_remision_endpoint_returns_409_with_existing_id(client):
    codes = available_codes(client, "E-15x30", limit=4)
    operations = catalog_ops()
    operations.append({"op_id": "op-sample-reuse-4", "entity": "muestras_campo", "action": "upsert", "local_id": "sample-reuse-4", "base_version": 1, "data": reuse_sample("sample-reuse-4", codes[:4])})
    client.post("/api/sync/batches", json={"device_id": "device-reuse-3", "client_clock": "2026-08-18T23:59:00-05:00", "operations": operations}, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-reuse-3:batch-1"})

    duplicate = client.post(
        "/api/remisiones",
        json={
            "numero_remision": "REM-REUSE-1",
            "fecha_colado": "2026-08-18T23:30:00-05:00",
            "concretera_nombre": "Concretera Reuse QA",
            "obra": {"nombre": "Obra Reuse QA"},
            "cliente": {"razon_social": "Cliente Reuse QA"},
        },
        headers={"X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local"},
    )
    assert duplicate.status_code == 409
    detail = duplicate.json()["detail"]
    assert detail["error"]
    assert detail["existing_id"]

    remisiones = client.get("/api/remisiones").json()
    assert len(remisiones) == 1
    assert remisiones[0]["id"] == detail["existing_id"]