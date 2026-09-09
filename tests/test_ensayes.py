from sqlalchemy import select

from app import models as m
from app.database import SessionLocal

from test_lims_flow import auth, sync_payload

import hashlib


def _create_muestra(client, local_id="ensayes-sample-1"):
    resp = client.post("/api/sync/batches", json=sync_payload(local_id=local_id, op_id=f"op-{local_id}", device_id="device-ensayes"), headers=auth("tecnico_laboratorio") | {"Idempotency-Key": f"device-ensayes:{local_id}"})
    assert resp.status_code == 200
    return resp.json()["results"][0]["server_id"]


def _capture_approve_first(client, report):
    specimen = report["especimenes"][0]
    received = client.post(f"/api/especimenes/{specimen['id']}/recepcion", json={"ubicacion_codigo": "RUPTURA"}, headers=auth("tecnico_laboratorio"))
    assert received.status_code == 200
    result = client.post(f"/api/especimenes/{specimen['id']}/ensaye", json={"tipo_ensaye": "compresion", "masa_kg": 12.345, "carga_maxima_kgf": 45000, "tipo_falla": "Cono"}, headers=auth("tecnico_laboratorio"))
    assert result.status_code == 200
    approved = client.post(f"/api/resultados/{result.json()['id']}/aprobar", headers=auth("jefatura_laboratorio"))
    assert approved.status_code == 200
    return result.json()


def test_ensaye_report_create_and_headers(client):
    muestra_id = _create_muestra(client)

    created = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("tecnico_laboratorio"))
    assert created.status_code == 200
    report = created.json()

    assert report["folio"].startswith("20")
    assert report["estado"] == "borrador"
    assert report["fecha_colado"] is not None
    assert report["fc_diseno_kg_cm2"] == 250
    assert report["edad_maxima_dias"] == 28
    assert report["tipo_molde_codigo"] == "E-15x30"
    assert report["avance"] == {"total": 4, "ensayados": 0, "aprobados": 0}
    assert report["cliente"]["razon_social"] == "Cliente QA"
    assert report["obra"]["nombre"] == "Obra QA"
    assert len(report["especimenes"]) == 4

    again = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("tecnico_laboratorio"))
    assert again.status_code == 200
    assert again.json()["id"] == report["id"]
    assert again.json()["folio"] == report["folio"]


def test_ensaye_report_requiere_rol(client):
    muestra_id = _create_muestra(client, "ensayes-sample-rol")
    resp = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("residente_obra"))
    assert resp.status_code == 403


def test_ensaye_report_refleja_resultados(client):
    muestra_id = _create_muestra(client, "ensayes-sample-ruptura")
    report = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("jefatura_laboratorio")).json()
    specimens = report["especimenes"]

    client.post("/api/jobs/mark-ready", headers=auth("tecnico_laboratorio"))

    first = specimens[0]
    client.post(f"/api/especimenes/{first['id']}/recepcion", json={"ubicacion_codigo": "RUPTURA"}, headers=auth("tecnico_laboratorio"))
    ensaye = client.post(
        f"/api/especimenes/{first['id']}/ensaye",
        json={
            "tipo_ensaye": "compresion",
            "masa_kg": 12.345,
            "carga_maxima_kgf": 45000,
            "tipo_falla": "Cono",
            "observaciones": "Ensayado a la edad programada",
        },
        headers=auth("tecnico_laboratorio"),
    )
    assert ensaye.status_code == 200
    assert ensaye.json()["estado"] == "capturado"

    detail = client.get(f"/api/ensayes/reportes/{report['id']}").json()
    assert detail["avance"]["ensayados"] == 1
    r1 = next(s for s in detail["especimenes"] if s["id"] == first["id"])
    assert r1["resultado"]["masa_kg"] == 12.345
    assert r1["resultado"]["carga_maxima_kgf"] == 45000
    assert r1["resultado"]["tipo_falla"] == "Cono"
    assert r1["resultado"]["estado"] == "capturado"


def test_muestras_sin_reporte(client):
    lista = client.get("/api/ensayes/muestras-sin-reporte").json()
    assert lista == []

    muestra_id = _create_muestra(client, "ensayes-sample-sin-reporte")
    lista = client.get("/api/ensayes/muestras-sin-reporte").json()
    assert [s["id"] for s in lista] == [muestra_id]

    client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("jefatura_laboratorio"))
    lista = client.get("/api/ensayes/muestras-sin-reporte").json()
    assert [s["id"] for s in lista] == []


def test_ensaye_audit_registra_creacion(client):
    muestra_id = _create_muestra(client, "ensayes-sample-audit")
    report = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("jefatura_laboratorio")).json()
    with SessionLocal() as db:
        audits = db.scalars(select(m.AuditLog).where(m.AuditLog.entidad == "informes", m.AuditLog.entidad_id == report["id"])).all()
    assert any(row.accion == "crear" for row in audits)


def test_ensaye_report_emitido_descarga_archivo(client):
    muestra_id = _create_muestra(client, "ensayes-sample-archivo")
    report = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("jefatura_laboratorio")).json()

    pendiente = client.get(f"/api/ensayes/reportes/{report['id']}/archivo")
    assert pendiente.status_code == 404

    _capture_approve_first(client, report)

    emitido = client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio"))
    assert emitido.status_code == 200

    detail = client.get(f"/api/ensayes/reportes/{report['id']}").json()
    assert detail["estado"] == "emitido"
    assert detail["file_url"] == f"/api/ensayes/reportes/{report['id']}/archivo"
    assert detail["verify_url"]

    archivo = client.get(detail["file_url"])
    assert archivo.status_code == 200
    assert archivo.headers["content-type"] == "application/pdf"
    assert archivo.content.startswith(b"%PDF")
    assert ".pdf" in archivo.headers["content-disposition"]
    assert hashlib.sha256(archivo.content).hexdigest() == emitido.json()["pdf_sha256"]

    verify = client.get(detail["verify_url"])
    assert verify.status_code == 200
    assert verify.json()["folio"] == report["folio"]


def test_informe_anular_y_verificacion_publica(client):
    muestra_id = _create_muestra(client, "ensayes-sample-anular")
    report = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("jefatura_laboratorio")).json()
    _capture_approve_first(client, report)
    emitido = client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio"))
    assert emitido.status_code == 200
    assert emitido.json()["estado"] == "emitido"

    verify = client.get(emitido.json()["verify_url"])
    assert verify.status_code == 200
    body = verify.json()
    assert body["vigente"] is True
    assert body["estado"] == "vigente"
    assert body["version"] == 1
    assert body["laboratorio"]["nombre"]

    pagina = client.get(emitido.json()["public_url"])
    assert pagina.status_code == 200
    assert "text/html" in pagina.headers["content-type"]

    sin_motivo = client.post(f"/api/informes/{report['id']}/anular", json={}, headers=auth("jefatura_laboratorio"))
    assert sin_motivo.status_code == 422

    prohibido = client.post(f"/api/informes/{report['id']}/anular", json={"reason": "intento"}, headers=auth("residente_obra"))
    assert prohibido.status_code == 403

    anulado = client.post(f"/api/informes/{report['id']}/anular", json={"reason": "Carga mal registrada"}, headers=auth("jefatura_laboratorio"))
    assert anulado.status_code == 200
    assert anulado.json()["estado"] == "anulado"

    repetida = client.post(f"/api/informes/{report['id']}/anular", json={"reason": "reintento"}, headers=auth("administrador"))
    assert repetida.status_code == 409

    detail = client.get(f"/api/ensayes/reportes/{report['id']}").json()
    assert detail["estado"] == "anulado"

    lista = [r["id"] for r in client.get("/api/ensayes/reportes").json()]
    assert report["id"] not in lista

    verify = client.get(anulado.json()["verify_url"])
    assert verify.status_code == 200
    assert verify.json()["vigente"] is False
    assert verify.json()["estado"] == "anulado"


def test_informe_rectificar_versiona_pdf(client):
    muestra_id = _create_muestra(client, "ensayes-sample-rectificar")
    report = client.post("/api/ensayes/reportes", json={"muestra_id": muestra_id}, headers=auth("jefatura_laboratorio")).json()
    _capture_approve_first(client, report)

    borrador = client.post(f"/api/informes/{report['id']}/rectificar", json={"reason": "aun es borrador"}, headers=auth("jefatura_laboratorio"))
    assert borrador.status_code == 409

    primera = client.post(f"/api/informes/{report['id']}/emitir", headers=auth("jefatura_laboratorio"))
    assert primera.status_code == 200
    hash_primero = primera.json()["pdf_sha256"]

    sin_motivo = client.post(f"/api/informes/{report['id']}/rectificar", json={}, headers=auth("jefatura_laboratorio"))
    assert sin_motivo.status_code == 422

    rectificado = client.post(f"/api/informes/{report['id']}/rectificar", json={"reason": "Resistencia corregida por recalculo"}, headers=auth("jefatura_laboratorio"))
    assert rectificado.status_code == 200
    data = rectificado.json()
    assert data["estado"] == "rectificado"
    assert data["version"] == 2
    assert data["pdf_sha256"] != hash_primero

    archivo = client.get(f"/api/ensayes/reportes/{report['id']}/archivo")
    assert archivo.status_code == 200
    assert hashlib.sha256(archivo.content).hexdigest() == data["pdf_sha256"]

    verify = client.get(data["verify_url"])
    assert verify.status_code == 200
    assert verify.json()["vigente"] is True
    assert verify.json()["estado"] == "vigente"
    assert verify.json()["version"] == 2
