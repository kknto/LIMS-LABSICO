import hashlib

from sqlalchemy import select

from app import models as m
from app.database import SessionLocal
from test_lims_flow import auth, sync_payload


def create_sample(client, local_id):
    response = client.post("/api/sync/batches", json=sync_payload(local_id=local_id, op_id=f"op-{local_id}", device_id="pilot-device"), headers=auth("laboratorista_campo"))
    assert response.status_code == 200
    assert response.json()["conflicts"] == []
    return response.json()["results"][0]["server_id"]


def capture_and_approve(client, sample_id):
    specimen = client.get(f"/api/muestras/{sample_id}").json()["especimenes"][0]
    assert client.post(f"/api/especimenes/{specimen['id']}/recepcion", json={"ubicacion_codigo": "RUPTURA"}, headers=auth("tecnico_laboratorio")).status_code == 200
    captured = client.post(f"/api/especimenes/{specimen['id']}/ensaye", json={"tipo_ensaye": "compresion", "carga_maxima_kgf": 42000, "masa_kg": 12.1, "equipo_codigo": "PRENSA-01"}, headers=auth("tecnico_laboratorio"))
    assert captured.status_code == 200
    assert client.post(f"/api/resultados/{captured.json()['id']}/aprobar", headers=auth("jefatura_laboratorio")).status_code == 200
    return captured.json()["id"]


def test_field_user_cannot_escalate_personal_by_rest_or_sync(client):
    direct = client.post("/api/personal", json={"nombre": "Intruso", "rol": "administrador", "password": "password123"}, headers=auth("laboratorista_campo"))
    assert direct.status_code == 403
    payload = {"device_id": "field-device", "operations": [{"op_id": "escalate-1", "entity": "personal", "action": "create", "local_id": "intruso", "data": {"nombre": "Intruso", "rol": "administrador", "password": "password123"}}]}
    synced = client.post("/api/sync/batches", json=payload, headers=auth("laboratorista_campo"))
    assert synced.status_code == 200
    assert synced.json()["conflicts"][0]["error"] == "operacion_rechazada"


def test_sync_rejects_reused_op_id_with_different_payload(client):
    first = sync_payload(local_id="same-local", op_id="same-op", device_id="same-device")
    assert client.post("/api/sync/batches", json=first).json()["results"]
    changed = sync_payload(local_id="same-local", op_id="same-op", device_id="same-device")
    changed["operations"][0]["data"]["elemento"] = "Elemento alterado"
    body = client.post("/api/sync/batches", json=changed).json()
    assert body["results"] == []
    assert body["conflicts"][0]["error"] == "op_id_reutilizado"


def test_evidence_upload_is_idempotent_and_hash_verified(client):
    sample_id = create_sample(client, "evidence-sample")
    content = b"foto-piloto"
    digest = hashlib.sha256(content).hexdigest()
    first = client.put(f"/api/muestras/{sample_id}/evidencias/photo-1", data={"tipo": "foto", "sha256": digest}, files={"file": ("foto.jpg", content, "image/jpeg")}, headers=auth("laboratorista_campo"))
    assert first.status_code == 200
    assert first.json()["available"] is True
    downloaded = client.get(first.json()["file_url"], headers=auth("laboratorista_campo"))
    assert downloaded.content == content
    assert downloaded.headers["x-content-sha256"] == digest
    mismatch = client.put(f"/api/muestras/{sample_id}/evidencias/photo-2", data={"tipo": "foto", "sha256": "0" * 64}, files={"file": ("foto.jpg", content, "image/jpeg")}, headers=auth("laboratorista_campo"))
    assert mismatch.status_code == 422


def test_partial_report_requires_approval_and_keeps_historical_versions(client):
    sample_id = create_sample(client, "report-history")
    report = client.post("/api/ensayes/reportes", json={"muestra_id": sample_id}, headers=auth("jefatura_laboratorio")).json()
    assert client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio")).status_code == 409
    result_id = capture_and_approve(client, sample_id)
    first = client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio")).json()
    old_pdf = client.get(f"/api/ensayes/reportes/{report['id']}/archivo?version=1").content
    rectified = client.post(f"/api/resultados/{result_id}/rectificar", json={"reason": "Corrección de carga", "carga_maxima_kgf": 43000}, headers=auth("jefatura_laboratorio"))
    assert rectified.status_code == 200
    assert rectified.json()["revision"] == 2
    old_verify = client.get(first["verify_url"]).json()
    assert old_verify["vigente"] is False
    assert old_verify["estado"] == "pendiente_rectificacion"
    assert client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio")).status_code == 409
    assert client.post(f"/api/resultados/{rectified.json()['id']}/aprobar", headers=auth("jefatura_laboratorio")).status_code == 200
    second = client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio")).json()
    assert second["version"] == 2
    assert client.get(f"/api/ensayes/reportes/{report['id']}/archivo?version=1").content == old_pdf
    with SessionLocal() as db:
        versions = db.scalars(select(m.InformeVersion).where(m.InformeVersion.informe_id == report["id"]).order_by(m.InformeVersion.version)).all()
        assert [(row.version, row.tipo, row.estado) for row in versions] == [(1, "parcial", "pendiente_rectificacion"), (2, "parcial", "vigente")]
