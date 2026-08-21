from datetime import date, timedelta

from sqlalchemy import func, select

from app import models as m
from app.database import SessionLocal


def sample_payload(local_id="sample-local-1", slump=12, inventory_codes=None):
    specimens = [
        {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": 7},
        {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": 14},
        {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": 28},
        {"tipo_molde_codigo": "e-10x20", "edad_programada_dias": 28},
    ]
    if inventory_codes is not None:
        specimens = [
            {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": age, "inventario_item_codigo": code}
            for age, code in zip([7, 14, 28, 28], inventory_codes)
        ]
    return {
        "local_id": local_id,
        "estado": "cerrada_en_campo",
        "fecha_muestreo": "2026-08-17T23:30:00-05:00",
        "localizacion": "Cancun, Q. Roo",
        "elemento": "Losa nivel 1",
        "cliente": {"razon_social": "Cliente QA"},
        "obra": {"nombre": "Obra QA", "localizacion": "Cancun"},
        "laboratorista": {"nombre": "Campo QA", "rol": "laboratorista_campo", "email": "campo.qa@lims.local"},
        "residente": {"nombre": "Residente QA", "rol": "residente_obra"},
        "tiempos": {
            "salida_planta": "2026-08-17T21:40:00-05:00",
            "llegada_obra": "2026-08-17T22:20:00-05:00",
            "inicio_descarga": "2026-08-17T22:35:00-05:00",
            "fin_descarga": "2026-08-17T23:55:00-05:00",
        },
        "mezcla": {
            "concretera": {"nombre": "Concretera QA"},
            "remision": "REM-QA-1",
            "camion": "C-7",
            "volumen_m3": 7,
            "resistencia_diseno_kg_cm2": 250,
            "tma_mm": 19,
            "revenimiento_nominal_cm": 12,
            "revenimiento_tolerancia_cm": 2.5,
            "revenimiento_obtenido_cm": slump,
            "temperatura_ambiente_c": 30,
            "temperatura_concreto_c": 29,
        },
        "especimenes": specimens,
        "evidencias": [
            {"tipo": "foto", "storage_key": "offline/sample/foto.jpg", "mime_type": "image/jpeg", "sha256": "a" * 64},
            {"tipo": "firma_residente", "storage_key": "offline/sample/firma-residente.json", "mime_type": "application/json", "sha256": "b" * 64, "metadata": {"schema": "lims-signature-v1"}},
        ],
    }


def sync_payload(local_id="sample-local-1", op_id="op-1", device_id="device-qa-1", inventory_codes=None):
    return {
        "device_id": device_id,
        "client_clock": "2026-08-17T23:59:00-05:00",
        "operations": [
            {
                "op_id": op_id,
                "entity": "muestras_campo",
                "action": "upsert",
                "local_id": local_id,
                "base_version": 1,
                "data": sample_payload(local_id=local_id, inventory_codes=inventory_codes),
            }
        ],
    }


def auth(role):
    return {"X-Role": role, "X-User-Email": f"{role}@lims.local"}


def test_sync_batch_is_idempotent_and_creates_specimens(client):
    first = client.post("/api/sync/batches", json=sync_payload(), headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-qa-1:batch-1"})
    second = client.post("/api/sync/batches", json=sync_payload(), headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-qa-1:batch-1"})

    assert first.status_code == 200
    assert second.status_code == 200
    first_body = first.json()
    second_body = second.json()
    assert first_body["results"][0]["server_id"] == second_body["results"][0]["server_id"]

    muestras = client.get("/api/muestras").json()
    assert len(muestras) == 1
    assert muestras[0]["folio"].startswith("2026-M-")
    assert len(muestras[0]["especimenes"]) == 4


def test_cliente_crud_logical_delete_and_audit(client):
    created = client.post(
        "/api/clientes",
        json={"codigo": "CLI-QA", "razon_social": "Cliente Catalogo QA", "rfc": "XAXX010101000"},
        headers=auth("jefatura_laboratorio"),
    )
    assert created.status_code == 200
    cliente_id = created.json()["id"]

    updated = client.patch(
        f"/api/clientes/{cliente_id}",
        json={"contacto_nombre": "Compras QA", "contacto_telefono": "9980000000"},
        headers=auth("jefatura_laboratorio"),
    )
    assert updated.status_code == 200
    assert updated.json()["contacto_nombre"] == "Compras QA"

    deleted = client.delete(f"/api/clientes/{cliente_id}", headers=auth("jefatura_laboratorio"))
    assert deleted.status_code == 200
    assert deleted.json()["is_active"] is False
    assert all(row["id"] != cliente_id for row in client.get("/api/clientes").json())

    with SessionLocal() as db:
        audits = db.scalars(select(m.AuditLog).where(m.AuditLog.entidad == "clientes", m.AuditLog.entidad_id == cliente_id)).all()
    assert {row.accion for row in audits} >= {"crear", "editar", "baja_logica"}


def test_obra_crud_logical_delete_and_audit(client):
    cliente = client.post("/api/clientes", json={"razon_social": "Cliente Obra QA"}, headers=auth("jefatura_laboratorio")).json()
    created = client.post(
        f"/api/clientes/{cliente['id']}/obras",
        json={"codigo": "OB-QA", "nombre": "Obra Catalogo QA", "localizacion": "Cancun"},
        headers=auth("jefatura_laboratorio"),
    )
    assert created.status_code == 200
    obra_id = created.json()["id"]

    updated = client.patch(f"/api/obras/{obra_id}", json={"procedencia_default": "Planta Norte"}, headers=auth("jefatura_laboratorio"))
    assert updated.status_code == 200
    assert updated.json()["procedencia_default"] == "Planta Norte"

    deleted = client.delete(f"/api/obras/{obra_id}", headers=auth("jefatura_laboratorio"))
    assert deleted.status_code == 200
    assert deleted.json()["is_active"] is False
    assert all(row["id"] != obra_id for row in client.get(f"/api/clientes/{cliente['id']}/obras").json())

    with SessionLocal() as db:
        audits = db.scalars(select(m.AuditLog).where(m.AuditLog.entidad == "obras", m.AuditLog.entidad_id == obra_id)).all()
    assert {row.accion for row in audits} >= {"crear", "editar", "baja_logica"}


def test_cliente_rejects_duplicate_by_code_or_normalized_name(client):
    first = client.post("/api/clientes", json={"codigo": "DUP-QA", "razon_social": "Cliente Duplicado QA"}, headers=auth("jefatura_laboratorio"))
    assert first.status_code == 200

    by_code = client.post("/api/clientes", json={"codigo": "DUP-QA", "razon_social": "Otro Cliente"}, headers=auth("jefatura_laboratorio"))
    assert by_code.status_code == 409

    by_name = client.post("/api/clientes", json={"razon_social": "  CLIENTE   DUPLICADO qa  "}, headers=auth("jefatura_laboratorio"))
    assert by_name.status_code == 409


def test_cliente_rejects_invalid_phone_and_email(client):
    bad_phone = client.post(
        "/api/clientes",
        json={"razon_social": "Cliente Telefono Malo", "contacto_telefono": "998CASAS"},
        headers=auth("jefatura_laboratorio"),
    )
    assert bad_phone.status_code == 422
    assert "telefono" in bad_phone.json()["detail"]

    bad_email = client.post(
        "/api/clientes",
        json={"razon_social": "Cliente Email Malo", "contacto_email": "correo sin arroba"},
        headers=auth("jefatura_laboratorio"),
    )
    assert bad_email.status_code == 422
    assert "email" in bad_email.json()["detail"]

    good = client.post(
        "/api/clientes",
        json={"razon_social": "Cliente Telefono Bueno", "contacto_telefono": "+52 (998) 123-4567", "contacto_email": "CONTACTO@CLIENTE.COM"},
        headers=auth("jefatura_laboratorio"),
    )
    assert good.status_code == 200
    assert good.json()["contacto_telefono"] == "+52 (998) 123-4567"
    assert good.json()["contacto_email"] == "contacto@cliente.com"


def test_personal_crud_logical_delete_validation_and_audit(client):
    created = client.post(
        "/api/personal",
        json={"nombre": "Tecnico Catalogo QA", "rol": "laboratorista_campo", "email": "TECNICO.QA@LIMS.LOCAL", "telefono": "+52 998 111 2233"},
        headers=auth("jefatura_laboratorio"),
    )
    assert created.status_code == 200
    person_id = created.json()["id"]
    assert created.json()["email"] == "tecnico.qa@lims.local"

    invalid = client.post(
        "/api/personal",
        json={"nombre": "Tecnico Malo", "rol": "laboratorista_campo", "telefono": "998CASAS"},
        headers=auth("jefatura_laboratorio"),
    )
    assert invalid.status_code == 422

    updated = client.patch(
        f"/api/personal/{person_id}",
        json={"telefono": "(998) 222-3344", "numero_acreditacion": "ac-55"},
        headers=auth("jefatura_laboratorio"),
    )
    assert updated.status_code == 200
    assert updated.json()["telefono"] == "(998) 222-3344"
    assert updated.json()["numero_acreditacion"] == "AC-55"

    deleted = client.delete(f"/api/personal/{person_id}", headers=auth("jefatura_laboratorio"))
    assert deleted.status_code == 200
    assert deleted.json()["is_active"] is False
    assert all(row["id"] != person_id for row in client.get("/api/personal").json())

    with SessionLocal() as db:
        audits = db.scalars(select(m.AuditLog).where(m.AuditLog.entidad == "personal", m.AuditLog.entidad_id == person_id)).all()
    assert {row.accion for row in audits} >= {"crear", "editar", "baja_logica"}


def test_personal_delete_rejects_when_active_samples_exist(client):
    response = client.post("/api/sync/batches", json=sync_payload())
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()
    person = next(row for row in client.get("/api/personal").json() if row["nombre"] == "Campo QA")

    deleted = client.delete(f"/api/personal/{person['id']}", headers=auth("jefatura_laboratorio"))
    assert deleted.status_code == 409
    assert sample["laboratorista"] == "Campo QA"


def test_sync_batch_creates_personal_and_sample_with_local_id(client):
    payload = sync_payload(local_id="sample-local-personal", op_id="sample-op-personal", device_id="device-personal")
    sample = payload["operations"][0]["data"]
    sample["laboratorista"] = {"local_id": "per-local-1", "nombre": "Tecnico Offline QA", "rol": "laboratorista_campo", "email": "offline.qa@lims.local"}
    payload["operations"] = [
        {
            "op_id": "per-op-1",
            "entity": "personal",
            "action": "create",
            "local_id": "per-local-1",
            "base_version": 1,
            "data": sample["laboratorista"],
        },
        payload["operations"][0],
    ]

    response = client.post("/api/sync/batches", json=payload, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-personal:batch-1"})
    body = response.json()
    assert response.status_code == 200
    assert body["conflicts"] == []
    assert body["id_map"]["per-local-1"]
    muestra = client.get(f"/api/muestras/{body['results'][-1]['server_id']}").json()
    assert muestra["laboratorista"] == "Tecnico Offline QA"


def test_cliente_delete_rejects_when_active_samples_exist(client):
    response = client.post("/api/sync/batches", json=sync_payload())
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()
    cliente = next(row for row in client.get("/api/clientes").json() if row["razon_social"] == sample["cliente"])

    deleted = client.delete(f"/api/clientes/{cliente['id']}", headers=auth("jefatura_laboratorio"))
    assert deleted.status_code == 409


def test_sync_batch_creates_cliente_obra_and_sample_with_local_ids(client):
    payload = sync_payload(local_id="sample-local-catalog", op_id="sample-op-catalog", device_id="device-catalog")
    sample = payload["operations"][0]["data"]
    sample["cliente"] = {"local_id": "cli-local-1", "razon_social": "Cliente Offline QA", "codigo": "CLI-OFF"}
    sample["obra"] = {"local_id": "obra-local-1", "cliente_local_id": "cli-local-1", "nombre": "Obra Offline QA", "localizacion": "Merida"}
    payload["operations"] = [
        {
            "op_id": "cli-op-1",
            "entity": "clientes",
            "action": "create",
            "local_id": "cli-local-1",
            "base_version": 1,
            "data": sample["cliente"],
        },
        {
            "op_id": "obra-op-1",
            "entity": "obras",
            "action": "create",
            "local_id": "obra-local-1",
            "base_version": 1,
            "data": sample["obra"],
        },
        payload["operations"][0],
    ]

    response = client.post("/api/sync/batches", json=payload, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-catalog:batch-1"})
    body = response.json()
    assert response.status_code == 200
    assert body["conflicts"] == []
    assert body["id_map"]["cli-local-1"]
    assert body["id_map"]["obra-local-1"]

    muestra = client.get(f"/api/muestras/{body['results'][-1]['server_id']}").json()
    assert muestra["cliente"] == "Cliente Offline QA"
    assert muestra["obra"] == "Obra Offline QA"


def test_remision_crud_trace_and_qr_verification(client):
    created = client.post(
        "/api/remisiones",
        json={
            "cliente": {"razon_social": "Cliente Remision QA"},
            "obra": {"nombre": "Obra Remision QA", "localizacion": "Cancun"},
            "concretera": {"nombre": "Concretera Remision QA"},
            "numero_remision": "REM-CONC-001",
            "camion": "TR-9",
            "volumen_m3": 7.5,
            "fecha_colado": "2026-08-18T10:15:00-05:00",
        },
        headers=auth("jefatura_laboratorio"),
    )
    assert created.status_code == 200
    remision = created.json()
    assert remision["folio_interno"].startswith("REM-2026-")
    assert remision["verify_url"].endswith(f"/v/r/{remision['qr_token']}")

    duplicate = client.post(
        "/api/remisiones",
        json={
            "cliente_id": remision["cliente_id"],
            "obra_id": remision["obra_id"],
            "concretera_id": remision["concretera_id"],
            "numero_remision": "REM-CONC-001",
            "fecha_colado": "2026-08-18T12:00:00-05:00",
        },
        headers=auth("jefatura_laboratorio"),
    )
    assert duplicate.status_code == 409

    verified = client.get(f"/api/public/verify/remision/{remision['qr_token']}")
    assert verified.status_code == 200
    assert verified.json()["folio_interno"] == remision["folio_interno"]

    qr = client.get(f"/api/qr/remision/{remision['id']}.svg")
    assert qr.status_code == 200
    assert "svg" in qr.text


def test_remision_accepts_multiple_samples_and_generates_codes(client):
    remision = client.post(
        "/api/remisiones",
        json={
            "cliente": {"razon_social": "Cliente Multi Remision QA"},
            "obra": {"nombre": "Obra Multi Remision QA"},
            "concretera": {"nombre": "Concretera Multi QA"},
            "numero_remision": "MULTI-001",
            "fecha_colado": "2026-08-18T09:00:00-05:00",
        },
        headers=auth("jefatura_laboratorio"),
    ).json()
    first_payload = sample_payload(local_id="sample-multi-1")
    first_payload["especimenes"] = [
        {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": age}
        for age in [7, 14, 28, 28]
    ]
    second_payload = sample_payload(local_id="sample-multi-2")
    second_payload["especimenes"] = [
        {"tipo_molde_codigo": "E-15x30", "edad_programada_dias": age}
        for age in [7, 14, 28, 28]
    ]

    first = client.post(f"/api/remisiones/{remision['id']}/muestras", json=first_payload, headers=auth("laboratorista_campo"))
    second = client.post(f"/api/remisiones/{remision['id']}/muestras", json=second_payload, headers=auth("laboratorista_campo"))
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["codigo_muestra"].endswith("-01")
    assert second.json()["codigo_muestra"].endswith("-02")
    assert len(first.json()["especimenes"]) == 4
    assert first.json()["especimenes"][0]["codigo_especimen"].endswith("-C01")

    trace = client.get(f"/api/remisiones/{remision['id']}/trazabilidad")
    assert trace.status_code == 200
    assert len(trace.json()["muestras"]) == 2

    specimen = first.json()["especimenes"][0]
    verified = client.get(f"/api/public/verify/especimen/{specimen['qr_token']}")
    assert verified.status_code == 200
    assert verified.json()["codigo_especimen"] == specimen["codigo_especimen"]


def test_sync_batch_creates_remision_and_sample_with_local_id(client):
    payload = sync_payload(local_id="sample-local-remision", op_id="sample-op-remision", device_id="device-remision")
    sample = payload["operations"][0]["data"]
    sample["cliente"] = {"local_id": "cli-local-rem", "razon_social": "Cliente Remision Offline QA"}
    sample["obra"] = {"local_id": "obra-local-rem", "cliente_local_id": "cli-local-rem", "nombre": "Obra Remision Offline QA"}
    sample["remision"] = {"local_id": "rem-local-1", "numero_remision": "REM-OFF-001"}
    sample["remision_local_id"] = "rem-local-1"
    payload["operations"] = [
        {"op_id": "cli-rem-op", "entity": "clientes", "action": "create", "local_id": "cli-local-rem", "base_version": 1, "data": sample["cliente"]},
        {"op_id": "obra-rem-op", "entity": "obras", "action": "create", "local_id": "obra-local-rem", "base_version": 1, "data": sample["obra"]},
        {
            "op_id": "rem-op-1",
            "entity": "remisiones",
            "action": "create",
            "local_id": "rem-local-1",
            "base_version": 1,
            "data": {
                "local_id": "rem-local-1",
                "cliente_local_id": "cli-local-rem",
                "obra_local_id": "obra-local-rem",
                "numero_remision": "REM-OFF-001",
                "fecha_colado": "2026-08-17T23:30:00-05:00",
                "concretera": {"nombre": "Concretera QA"},
            },
        },
        payload["operations"][0],
    ]

    response = client.post("/api/sync/batches", json=payload, headers=auth("jefatura_laboratorio") | {"Idempotency-Key": "device-remision:batch-1"})
    body = response.json()
    assert response.status_code == 200
    assert body["conflicts"] == []
    assert body["id_map"]["rem-local-1"]
    muestra = client.get(f"/api/muestras/{body['results'][-1]['server_id']}").json()
    assert muestra["remision_id"] == body["id_map"]["rem-local-1"]
    assert muestra["codigo_muestra"].startswith("M-2026-")


def test_midnight_sampling_keeps_local_expected_test_date(client):
    response = client.post("/api/sync/batches", json=sync_payload())
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()

    seven_day = next(x for x in sample["especimenes"] if x["edad_programada_dias"] == 7)
    assert seven_day["fecha_ruptura_programada"].startswith("2026-08-24T23:30:00")


def test_daily_break_report_lists_scheduled_specimens_with_traceability(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()
    specimen = next(x for x in sample["especimenes"] if x["edad_programada_dias"] == 7)
    client.post(f"/api/especimenes/{specimen['id']}/recepcion", json={"ubicacion_codigo": "PILA-01"}, headers=auth("tecnico_laboratorio"))

    report = client.get("/api/reportes/rupturas-diarias", params={"fecha": "2026-08-24"}).json()

    assert report["fecha"] == "2026-08-24"
    assert report["totales"]["programados"] == 1
    row = report["especimenes"][0]
    assert row["grupo"] == "programado"
    assert row["codigo_especimen"] == specimen["codigo_especimen"]
    assert row["muestra"]["codigo_muestra"] == sample["codigo_muestra"]
    assert row["remision"]["numero_remision"] == sample["numero_remision"]
    assert row["cliente"]["razon_social"] == "Cliente QA"
    assert row["obra"]["nombre"] == "Obra QA"
    assert row["molde_fisico_codigo"] == "E-001"
    assert row["ubicacion_codigo"] == "PILA-01"
    assert row["verify_url"].endswith(f"/v/e/{row['qr_token']}")


def test_daily_break_report_includes_overdue_pending_separately(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample_id = response.json()["results"][0]["server_id"]
    specimen = next(x for x in client.get(f"/api/muestras/{sample_id}").json()["especimenes"] if x["edad_programada_dias"] == 7)

    report = client.get("/api/reportes/rupturas-diarias", params={"fecha": "2026-08-26", "include_vencidos": "true"}).json()

    assert report["totales"]["programados"] == 0
    assert report["totales"]["vencidos"] == 1
    assert report["especimenes"][0]["grupo"] == "vencido"
    assert report["especimenes"][0]["codigo_especimen"] == specimen["codigo_especimen"]


def test_daily_break_report_can_query_future_date_range(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()

    report = client.get(
        "/api/reportes/rupturas-diarias",
        params={"fecha_inicio": "2026-08-18", "fecha_fin": "2026-09-20", "include_vencidos": "false"},
    ).json()

    assert report["fecha_inicio"] == "2026-08-18"
    assert report["fecha_fin"] == "2026-09-20"
    assert report["totales"]["programados"] == 4
    assert {row["codigo_especimen"] for row in report["especimenes"]} == {row["codigo_especimen"] for row in sample["especimenes"]}


def test_daily_break_report_excludes_tested_by_default_and_can_include_them(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample_id = response.json()["results"][0]["server_id"]
    specimen_id = next(x for x in client.get(f"/api/muestras/{sample_id}").json()["especimenes"] if x["edad_programada_dias"] == 7)["id"]
    client.post(f"/api/especimenes/{specimen_id}/recepcion", json={"ubicacion_codigo": "RUPTURA"}, headers=auth("tecnico_laboratorio"))
    result = client.post(
        f"/api/especimenes/{specimen_id}/ensaye",
        json={"tipo_ensaye": "compresion", "fecha_ensaye": "2026-08-24T23:30:00-05:00", "carga_maxima_kgf": 40000, "equipo": {"codigo": "PRENSA-RD-01", "tipo": "prensa_compresion", "descripcion": "Prensa reporte", "requiere_calibracion": False}},
        headers=auth("tecnico_laboratorio"),
    )
    assert result.status_code == 200

    default_report = client.get("/api/reportes/rupturas-diarias", params={"fecha": "2026-08-24"}).json()
    include_report = client.get("/api/reportes/rupturas-diarias", params={"fecha": "2026-08-24", "include_ensayados": "true"}).json()

    assert default_report["totales"]["programados"] == 0
    assert include_report["totales"]["programados"] == 1
    assert include_report["especimenes"][0]["estado"] == "ensayado"
    assert include_report["especimenes"][0]["resultado"]["id"] == result.json()["id"]


def test_operation_summary_counts_today_breaks_and_inventory_alerts(client):
    client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))

    summary = client.get("/api/operacion/resumen", params={"fecha": "2026-08-24"}).json()

    assert summary["fecha"] == "2026-08-24"
    assert summary["especimenes_a_ensayar"] == 1
    assert "especimenes_por_recibir" in summary
    assert "inventario_critico" in summary
    assert summary["daily_break"]["totales"]["programados"] == 1


def test_traceability_search_finds_specimen_sample_remision_and_inventory(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()
    specimen = sample["especimenes"][0]

    by_specimen = client.get("/api/trazabilidad/buscar", params={"q": specimen["codigo_especimen"]}).json()
    assert by_specimen["tipo"] == "especimen"
    assert by_specimen["resumen"]["codigo_especimen"] == specimen["codigo_especimen"]
    assert by_specimen["resumen"]["molde_fisico"]["codigo"] == "E-001"
    assert by_specimen["resumen"]["lifecycle"][0]["status"] == "current"

    by_sample = client.get("/api/trazabilidad/buscar", params={"q": sample["codigo_muestra"]}).json()
    assert by_sample["tipo"] == "muestra"
    assert by_sample["resumen"]["codigo_muestra"] == sample["codigo_muestra"]

    by_remision = client.get("/api/trazabilidad/buscar", params={"q": sample["numero_remision"]}).json()
    assert by_remision["tipo"] == "remision"
    assert by_remision["resumen"]["totales"]["muestras"] == 1

    by_inventory = client.get("/api/trazabilidad/buscar", params={"q": "E-001"}).json()
    assert by_inventory["tipo"] == "inventario"
    assert by_inventory["resumen"]["asignacion_activa"]["especimen"]["codigo_especimen"] == specimen["codigo_especimen"]


def test_remision_expediente_and_alert_actions_are_audited(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample = client.get(f"/api/muestras/{response.json()['results'][0]['server_id']}").json()
    remisiones = client.get("/api/remisiones").json()
    remision = next(row for row in remisiones if row["numero_remision"] == sample["numero_remision"])

    expediente = client.get(f"/api/remisiones/{remision['id']}/expediente").json()
    assert expediente["folio_interno"] == remision["folio_interno"]
    assert expediente["totales"]["especimenes"] == 4
    assert expediente["muestras"][0]["especimenes_trazabilidad"][0]["molde_fisico"]["codigo"] == "E-001"

    alert = client.get("/api/alertas").json()[0]
    ack = client.post(f"/api/alertas/{alert['id']}/ack", headers=auth("jefatura_laboratorio"))
    resolved = client.post(f"/api/alertas/{alert['id']}/resolver", json={"reason": "Validado en prueba"}, headers=auth("jefatura_laboratorio"))

    assert ack.json()["estado"] == "reconocida"
    assert resolved.json()["estado"] == "resuelta"
    with SessionLocal() as db:
        audit_count = db.scalar(select(func.count()).select_from(m.AuditLog).where(m.AuditLog.entidad == "alertas"))
    assert audit_count >= 2


def test_csv_import_analyzes_bom_preview_and_executes_idempotently(client):
    csv_body = "\ufeffCliente,Obra,Fecha de Muestreo,Remision,Concretera,Elemento,No muestra,No especimen,Edad dias,Codigo especimen,Cilindro fisico,Resistencia\n"
    csv_body += "Cliente CSV,Obra CSV,2026-08-18T10:00:00-05:00,REM-CSV-1,Concretera CSV,Losa CSV,M-CSV-001,1,7,CSV-C01,E-090,310\n"
    csv_body += "Cliente CSV,Obra CSV,2026-08-18T10:00:00-05:00,REM-CSV-1,Concretera CSV,Losa CSV,M-CSV-001,2,14,CSV-C02,E-091,\n"
    csv_body += "Cliente CSV,Obra CSV,2026-08-18T10:00:00-05:00,REM-CSV-1,Concretera CSV,Losa CSV,M-CSV-001,3,28,CSV-C03,E-092,\n"
    csv_body += "Cliente CSV,Obra CSV,2026-08-18T10:00:00-05:00,REM-CSV-1,Concretera CSV,Losa CSV,M-CSV-001,4,28,CSV-C04,E-093,\n"

    analyzed = client.post(
        "/api/importaciones/csv/analizar",
        files={"file": ("historico.csv", csv_body.encode("utf-8"), "text/csv")},
        headers=auth("jefatura_laboratorio"),
    )
    assert analyzed.status_code == 200
    payload = analyzed.json()
    assert payload["encoding"] == "utf-8-sig"
    assert payload["total_filas"] == 4
    assert payload["filas_validas"] == 4
    assert payload["mapeo"]["mapped"]["cliente"] == "Cliente"

    preview = client.post(f"/api/importaciones/{payload['id']}/previsualizar", headers=auth("jefatura_laboratorio"))
    assert preview.status_code == 200
    assert preview.json()["summary"]["muestras_estimadas"] == 1
    assert preview.json()["summary"]["especimenes_estimados"] == 4

    executed = client.post(f"/api/importaciones/{payload['id']}/ejecutar", headers=auth("jefatura_laboratorio"))
    assert executed.status_code == 200
    assert executed.json()["summary"]["muestras_creadas"] == 1
    assert executed.json()["summary"]["resultados_creados"] == 1

    second = client.post(f"/api/importaciones/{payload['id']}/ejecutar", headers=auth("jefatura_laboratorio"))
    assert second.status_code == 200
    assert second.json()["summary"]["muestras_reusadas"] == 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(m.MuestraCampo).where(m.MuestraCampo.codigo_muestra == "M-CSV-001")) == 1
        assert db.scalar(select(func.count()).select_from(m.ImportacionMapeoLegacy).where(m.ImportacionMapeoLegacy.importacion_id == payload["id"])) >= 5

    trace = client.get("/api/trazabilidad/buscar", params={"q": "CSV-C01"}).json()
    assert trace["tipo"] == "especimen"
    assert trace["resumen"]["resultado"]["resistencia_kg_cm2"] == 310.0


def test_csv_import_accepts_appsheet_sample_rows_and_releases_legacy_molds(client):
    csv_body = (
        "Fecha de Muestreo,Cliente,Obra,Localizacion,Procedencia,Elemento,Revenimiento (cm),fc (Kg/cm2),Edad Cilindro,"
        "Tipo de Concreto,Concretera,TMA (mm),Cemento,No. Muestra,Remision,Camion,Volumen (m3),Salida Planta,Llegada Obra,"
        "Inicio Descarga,Fin Descarga,Revenimiento obtenido 1 (cm),Temp. Ambiente (C),Observaciones,Contenido aire %,E-15x30,"
        "e-10x20,V-50,No Especimenes,Especimen 1 (Dias),Especimen 2 (Dias),Especimen 3 (Dias),Especimen 4 (Dias),"
        "Laboratorista de Campo,Residente de Obra,Fecha de Ensaye-Cilindro 1,Fecha de Ensaye-Cilindro 2,"
        "Fecha de Ensaye-Cilindro 3,Fecha de Ensaye-Cilindro 4,Temp. Concreto (C),ID_Muestra\n"
    )
    csv_body += (
        '05/04/2024,View Tower,View Towers Cancun,Av Luis Donaldo Colosio,Cancun,Zapata,10+/-2.5cm,350,28,'
        'Estructural,Cemex,20,CPC40,1,249706837,5375,7.00,11:40,12:13,12:30,13:00,12,36.00,'
        '"Eje 7 entre X y Y",,"E-002 , E-009 , E-015 , E-061",,,4,7,14,28,28,Diego Castilla,Arq Jorge Coria,'
        '12/04/2024,19/04/2024,03/05/2024,03/05/2024,34.00,95\n'
    )

    analyzed = client.post(
        "/api/importaciones/csv/analizar",
        files={"file": ("appsheet.csv", csv_body.encode("utf-8-sig"), "text/csv")},
        headers=auth("jefatura_laboratorio"),
    )
    assert analyzed.status_code == 200
    payload = analyzed.json()
    assert payload["filas_validas"] == 1
    assert payload["filas_error"] == 0
    assert payload["filas"][0]["normalized"]["codigo_muestra"] == "CSV-95"
    assert payload["filas"][0]["normalized"]["specimens"][0]["codigo_especimen"] == "CSV-95-C01"

    preview = client.post(f"/api/importaciones/{payload['id']}/previsualizar", headers=auth("jefatura_laboratorio"))
    assert preview.status_code == 200
    assert preview.json()["summary"]["muestras_estimadas"] == 1
    assert preview.json()["summary"]["especimenes_estimados"] == 4

    executed = client.post(f"/api/importaciones/{payload['id']}/ejecutar", headers=auth("jefatura_laboratorio"))
    assert executed.status_code == 200
    assert executed.json()["summary"]["muestras_creadas"] == 1

    trace = client.get("/api/trazabilidad/buscar", params={"q": "CSV-95-C01"})
    assert trace.status_code == 200
    assert trace.json()["tipo"] == "especimen"
    remision_trace = client.get("/api/trazabilidad/buscar", params={"q": "249706837"})
    assert remision_trace.status_code == 200
    assert remision_trace.json()["tipo"] == "remision"

    with SessionLocal() as db:
        sample = db.scalar(select(m.MuestraCampo).where(m.MuestraCampo.codigo_muestra == "CSV-95"))
        assert sample is not None
        assert db.scalar(
            select(func.count())
            .select_from(m.AsignacionMoldeEspecimen)
            .where(m.AsignacionMoldeEspecimen.muestra_id == sample.id, m.AsignacionMoldeEspecimen.released_at.is_(None))
        ) == 0


def test_csv_import_marks_invalid_logistics_order_before_execute(client):
    csv_body = (
        "Fecha de Muestreo,Cliente,Obra,Elemento,Remision,Concretera,Salida Planta,Llegada Obra,Inicio Descarga,Fin Descarga,"
        "E-15x30,No Especimenes,Especimen 1 (Dias),Laboratorista de Campo,ID_Muestra\n"
        "10/02/2025,Cliente Tiempo,Obra Tiempo,Losa,REM-TIEMPO,Cemex,08:53,21:24,09:30,09:42,E-001,1,7,Tecnico Tiempo,500\n"
    )

    analyzed = client.post(
        "/api/importaciones/csv/analizar",
        files={"file": ("tiempos-invalidos.csv", csv_body.encode("utf-8"), "text/csv")},
        headers=auth("jefatura_laboratorio"),
    )

    assert analyzed.status_code == 200
    payload = analyzed.json()
    assert payload["filas_validas"] == 0
    assert payload["filas_error"] == 1
    assert "Tiempos de logistica fuera de orden" in payload["filas"][0]["errores"][0]


def test_csv_import_marks_invalid_mixture_values_before_execute(client):
    csv_body = (
        "Fecha de Muestreo,Cliente,Obra,Elemento,Remision,Concretera,Temp. Concreto (C),E-15x30,No Especimenes,"
        "Especimen 1 (Dias),Laboratorista de Campo,ID_Muestra\n"
        "10/02/2025,Cliente Temp,Obra Temp,Losa,REM-TEMP,Cemex,3096,E-001,1,7,Tecnico Temp,501\n"
    )

    analyzed = client.post(
        "/api/importaciones/csv/analizar",
        files={"file": ("temperatura-invalida.csv", csv_body.encode("utf-8"), "text/csv")},
        headers=auth("jefatura_laboratorio"),
    )

    assert analyzed.status_code == 200
    payload = analyzed.json()
    assert payload["filas_validas"] == 0
    assert payload["filas_error"] == 1
    assert "temperatura de concreto" in payload["filas"][0]["errores"][0]


def test_csv_import_appsheet_duplicate_legacy_ids_get_unique_sample_codes(client):
    header = (
        "Fecha de Muestreo,Cliente,Obra,Elemento,Remision,Concretera,E-15x30,No Especimenes,"
        "Especimen 1 (Dias),Laboratorista de Campo,ID_Muestra\n"
    )
    csv_body = header
    csv_body += "05/04/2024,Cliente Duplicado,Obra Duplicada,Losa,REM-DUP-1,Cemex,E-001,1,7,Tecnico Dup,95\n"
    csv_body += "06/04/2024,Cliente Duplicado,Obra Duplicada,Columna,REM-DUP-2,Cemex,E-002,1,7,Tecnico Dup,95\n"

    analyzed = client.post(
        "/api/importaciones/csv/analizar",
        files={"file": ("duplicados-appsheet.csv", csv_body.encode("utf-8"), "text/csv")},
        headers=auth("jefatura_laboratorio"),
    )
    assert analyzed.status_code == 200
    import_id = analyzed.json()["id"]

    preview = client.post(f"/api/importaciones/{import_id}/previsualizar", headers=auth("jefatura_laboratorio"))
    assert preview.status_code == 200
    assert preview.json()["summary"]["muestras_estimadas"] == 2

    executed = client.post(f"/api/importaciones/{import_id}/ejecutar", headers=auth("jefatura_laboratorio"))
    assert executed.status_code == 200
    assert executed.json()["summary"]["muestras_creadas"] == 2
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(m.MuestraCampo).where(m.MuestraCampo.codigo_muestra.like("CSV-95%"))) == 2


def test_csv_import_detects_missing_required_and_exports_errors(client):
    csv_body = "Cliente;Fecha de Muestreo;Remision\nCliente sin obra;2026-08-18T10:00:00-05:00;REM-ERR\n"
    analyzed = client.post(
        "/api/importaciones/csv/analizar",
        files={"file": ("errores.csv", csv_body.encode("latin-1"), "text/csv")},
        headers=auth("jefatura_laboratorio"),
    )

    assert analyzed.status_code == 200
    payload = analyzed.json()
    assert payload["delimiter"] == ";"
    assert payload["filas_error"] == 1
    assert "obra" in payload["mapeo"]["missing_required"]

    errors = client.get(f"/api/importaciones/{payload['id']}/errores.csv")
    assert errors.status_code == 200
    assert "Fila sin obra" in errors.text


def test_receiving_specimen_creates_physical_trace(client):
    response = client.post("/api/sync/batches", json=sync_payload())
    sample_id = response.json()["results"][0]["server_id"]
    specimen_id = client.get(f"/api/muestras/{sample_id}").json()["especimenes"][0]["id"]

    received = client.post(
        f"/api/especimenes/{specimen_id}/recepcion",
        json={"ubicacion_codigo": "PILA-01", "observaciones": "Ingreso a curado"},
        headers=auth("tecnico_laboratorio"),
    )

    assert received.status_code == 200
    assert received.json()["estado"] == "recibido_curado"
    assert received.json()["ubicacion_codigo"] == "PILA-01"


def test_expired_calibration_blocks_critical_result(client):
    response = client.post("/api/sync/batches", json=sync_payload())
    sample_id = response.json()["results"][0]["server_id"]
    specimen_id = client.get(f"/api/muestras/{sample_id}").json()["especimenes"][0]["id"]
    client.post(f"/api/especimenes/{specimen_id}/recepcion", json={"ubicacion_codigo": "RUPTURA"}, headers=auth("tecnico_laboratorio"))

    result = client.post(
        f"/api/especimenes/{specimen_id}/ensaye",
        json={
            "tipo_ensaye": "compresion",
            "fecha_ensaye": "2026-08-24T23:30:00-05:00",
            "carga_maxima_kgf": 40000,
            "equipo": {
                "codigo": "PRENSA-VENCIDA",
                "tipo": "prensa_compresion",
                "descripcion": "Prensa vencida",
                "numero_serie": "VENCIDA-1",
                "fecha_calibracion": str(date.today() - timedelta(days=400)),
                "fecha_vencimiento_calibracion": str(date.today() - timedelta(days=1)),
            },
        },
        headers=auth("tecnico_laboratorio"),
    )

    assert result.status_code == 409
    assert "calibracion vencida" in result.json()["detail"].lower()
    assert any(alert["tipo"] == "calibracion_vencida" for alert in client.get("/api/alertas").json())


def test_approved_result_is_immutable_and_report_is_verifiable(client):
    response = client.post("/api/sync/batches", json=sync_payload())
    sample_id = response.json()["results"][0]["server_id"]
    specimen_id = client.get(f"/api/muestras/{sample_id}").json()["especimenes"][0]["id"]
    client.post(f"/api/especimenes/{specimen_id}/recepcion", json={"ubicacion_codigo": "RUPTURA"}, headers=auth("tecnico_laboratorio"))
    result = client.post(
        f"/api/especimenes/{specimen_id}/ensaye",
        json={"tipo_ensaye": "compresion", "fecha_ensaye": "2026-08-24T23:30:00-05:00", "carga_maxima_kgf": 40000, "equipo": {"codigo": "PRENSA-01", "tipo": "prensa_compresion", "descripcion": "Prensa"}},
        headers=auth("tecnico_laboratorio"),
    ).json()

    approved = client.post(f"/api/resultados/{result['id']}/aprobar", headers=auth("jefatura_laboratorio"))
    assert approved.status_code == 200
    assert len(approved.json()["hash_resultado"]) == 64

    edit = client.patch(f"/api/resultados/{result['id']}", json={"observaciones": "editar"}, headers=auth("tecnico_laboratorio"))
    assert edit.status_code == 409

    report = client.post("/api/informes", json={"muestra_id": sample_id}, headers=auth("jefatura_laboratorio")).json()
    emitted = client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio")).json()
    verify = client.get(emitted["verify_url"])
    assert verify.status_code == 200
    assert verify.json()["folio"] == report["folio"]
    assert verify.json()["pdf_sha256"] == emitted["pdf_sha256"]


def test_bootstrap_includes_available_physical_mold_inventory(client):
    bootstrap = client.get("/api/catalogs/bootstrap").json()
    codes = {item["codigo"] for item in bootstrap["inventario_disponible"]}

    assert {"E-001", "E-010", "E-014", "E-056"}.issubset(codes)


def test_seeded_inventory_series_are_loaded(client):
    inventory = client.get("/api/inventario").json()
    codes = {item["codigo"] for item in inventory}

    for prefix in ["CR", "PLR", "VR", "CH", "TE", "CAR"]:
        assert {f"{prefix}{number:02d}" for number in range(1, 8)}.issubset(codes)
    assert {f"E-{number:03d}" for number in range(1, 101)}.issubset(codes)
    assert {f"e-{number:03d}" for number in range(1, 101)}.issubset(codes)
    assert {f"V{number:03d}" for number in range(1, 21)}.issubset(codes)
    assert "E-001" in codes
    assert "e-001" in codes


def test_sync_assigns_four_distinct_physical_molds(client):
    codes = ["E-001", "E-010", "E-014", "E-056"]
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=codes))

    assert response.status_code == 200
    assert response.json()["conflicts"] == []
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()
    assigned = [specimen["molde_fisico_codigo"] for specimen in sample["especimenes"]]
    assert assigned == codes

    inventory = client.get("/api/inventario", params={"estado": "reservado_campo"}).json()
    assert {item["codigo"] for item in inventory} == set(codes)


def test_duplicate_physical_mold_in_same_sample_returns_sync_conflict(client):
    codes = ["E-001", "E-001", "E-014", "E-056"]
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=codes))

    assert response.status_code == 200
    conflict = response.json()["conflicts"][0]
    assert conflict["error"] == "conflicto_inventario"
    assert conflict["conflicts"][0]["error"] == "molde_duplicado_en_muestra"
    assert client.get("/api/muestras").json() == []


def test_second_device_cannot_reuse_active_physical_mold(client):
    first_codes = ["E-001", "E-010", "E-014", "E-056"]
    second_codes = ["E-001", "E-011", "E-015", "E-057"]
    first = client.post("/api/sync/batches", json=sync_payload(local_id="sample-a", op_id="op-a", device_id="device-a", inventory_codes=first_codes))
    second = client.post("/api/sync/batches", json=sync_payload(local_id="sample-b", op_id="op-b", device_id="device-b", inventory_codes=second_codes))

    assert first.json()["conflicts"] == []
    conflict = second.json()["conflicts"][0]
    assert conflict["error"] == "conflicto_inventario"
    assert conflict["conflicts"][0]["error"] == "molde_no_disponible"


def test_releasing_mold_makes_it_available_and_keeps_history(client):
    codes = ["E-001", "E-010", "E-014", "E-056"]
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=codes))
    sample_id = response.json()["results"][0]["server_id"]
    specimen_id = client.get(f"/api/muestras/{sample_id}").json()["especimenes"][0]["id"]

    released = client.post(
        f"/api/especimenes/{specimen_id}/liberar-molde",
        json={"estado": "disponible", "reason": "Desmolde y limpieza terminada"},
        headers=auth("tecnico_laboratorio"),
    )

    assert released.status_code == 200
    assert released.json()["estado"] == "disponible"
    available = client.get("/api/inventario", params={"estado": "disponible"}).json()
    assert any(item["codigo"] == "E-001" for item in available)
    with SessionLocal() as db:
        item = db.scalar(select(m.InventarioItem).where(m.InventarioItem.codigo == "E-001"))
        assignments = db.scalars(select(m.AsignacionMoldeEspecimen).where(m.AsignacionMoldeEspecimen.inventario_item_id == item.id)).all()
        movements = db.scalars(select(m.MovimientoInventario).where(m.MovimientoInventario.inventario_item_id == item.id)).all()
        audits = db.scalars(select(m.AuditLog).where(m.AuditLog.entidad == "inventario_items", m.AuditLog.entidad_id == item.id)).all()
    assert len(assignments) == 1
    assert assignments[0].released_at is not None
    assert len(movements) >= 2
    assert {audit.accion for audit in audits} >= {"asignar_molde", "liberar_molde"}


def test_maintenance_or_inactive_molds_are_not_available(client):
    item = next(x for x in client.get("/api/inventario").json() if x["codigo"] == "E-001")

    moved = client.post(
        f"/api/inventario/{item['id']}/movimientos",
        json={"estado": "mantenimiento", "motivo": "Revision por golpe"},
        headers=auth("jefatura_laboratorio"),
    )

    assert moved.status_code == 200
    assert moved.json()["estado"] == "mantenimiento"
    bootstrap = client.get("/api/catalogs/bootstrap").json()
    assert all(item["codigo"] != "E-001" for item in bootstrap["inventario_disponible"])


def test_inventory_crud_rejects_duplicate_normalized_code(client):
    response = client.post(
        "/api/inventario",
        json={"codigo": " E-001 ", "categoria": "molde_cilindro", "tipo_molde_codigo": "E-15x30"},
        headers=auth("jefatura_laboratorio"),
    )

    assert response.status_code == 409
    assert "duplicado" in response.json()["detail"].lower()


def test_cannot_logically_delete_mold_with_active_assignment(client):
    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-001", "E-010", "E-014", "E-056"]))
    sample_id = response.json()["results"][0]["server_id"]
    sample = client.get(f"/api/muestras/{sample_id}").json()
    assert sample["especimenes"][0]["molde_fisico_codigo"] == "E-001"
    item = next(x for x in client.get("/api/inventario").json() if x["codigo"] == "E-001")

    deleted = client.delete(f"/api/inventario/{item['id']}", headers=auth("jefatura_laboratorio"))

    assert deleted.status_code == 409
    assert "asignacion activa" in deleted.json()["detail"].lower()


def test_close_calibration_updates_inventory_and_availability(client):
    created = client.post(
        "/api/inventario",
        json={
            "codigo": "TERM-01",
            "categoria": "equipo_auxiliar",
            "estado": "disponible",
            "condicion": "bueno",
            "requiere_calibracion": True,
            "fecha_vencimiento_calibracion": str(date.today() - timedelta(days=1)),
        },
        headers=auth("jefatura_laboratorio"),
    )
    assert created.status_code == 200
    item = created.json()
    assert item["calibration_status"] == "vencida"

    maintenance = client.post(
        f"/api/inventario/{item['id']}/mantenimientos",
        json={"tipo": "calibracion", "estado": "en_proceso", "fecha_programada": str(date.today())},
        headers=auth("jefatura_laboratorio"),
    )
    assert maintenance.status_code == 200

    closed = client.post(
        f"/api/mantenimientos/{maintenance.json()['id']}/cerrar",
        json={
            "estado_inventario": "disponible",
            "fecha_ultima_calibracion": str(date.today()),
            "fecha_vencimiento_calibracion": str(date.today() + timedelta(days=365)),
            "certificado_url": "certificados/term-01.pdf",
            "proveedor": "Proveedor QA",
        },
        headers=auth("jefatura_laboratorio"),
    )

    assert closed.status_code == 200
    updated = next(x for x in client.get("/api/inventario").json() if x["codigo"] == "TERM-01")
    assert updated["estado"] == "disponible"
    assert updated["calibration_status"] == "vigente"
    assert updated["fecha_vencimiento_calibracion"] == str(date.today() + timedelta(days=365))


def test_expired_calibrated_mold_is_excluded_from_bootstrap_and_sync(client):
    created = client.post(
        "/api/inventario",
        json={
            "codigo": "E-15x30 090",
            "categoria": "molde_cilindro",
            "tipo_molde_codigo": "E-15x30",
            "estado": "disponible",
            "condicion": "bueno",
            "requiere_calibracion": True,
            "fecha_vencimiento_calibracion": str(date.today() - timedelta(days=1)),
        },
        headers=auth("jefatura_laboratorio"),
    )
    assert created.status_code == 200

    bootstrap = client.get("/api/catalogs/bootstrap").json()
    assert all(item["codigo"] != "E-15x30 090" for item in bootstrap["inventario_disponible"])

    response = client.post("/api/sync/batches", json=sync_payload(inventory_codes=["E-15x30 090", "E-001", "E-010", "E-014"]))
    conflict = response.json()["conflicts"][0]
    assert conflict["error"] == "conflicto_inventario"
    assert conflict["conflicts"][0]["motivo"] == "calibracion_vencida"


def test_inventory_alerts_include_calibration_and_overdue_maintenance(client):
    item = client.post(
        "/api/inventario",
        json={
            "codigo": "CAL-ALERTA-01",
            "categoria": "equipo_auxiliar",
            "estado": "disponible",
            "condicion": "bueno",
            "requiere_calibracion": True,
            "fecha_vencimiento_calibracion": str(date.today() + timedelta(days=10)),
        },
        headers=auth("jefatura_laboratorio"),
    ).json()
    client.post(
        f"/api/inventario/{item['id']}/mantenimientos",
        json={"tipo": "preventivo", "estado": "programado", "fecha_programada": str(date.today() - timedelta(days=1))},
        headers=auth("jefatura_laboratorio"),
    )

    alerts = client.get("/api/inventario/alertas").json()
    types = {alert["tipo"] for alert in alerts}

    assert "calibracion_proxima_vencer" in types
    assert "mantenimiento_vencido" in types
