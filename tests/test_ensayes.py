from sqlalchemy import select

from app import models as m
from app.database import SessionLocal

from test_lims_flow import auth, sync_payload

import hashlib


def _create_muestra(client, local_id="ensayes-sample-1"):
    resp = client.post("/api/sync/batches", json=sync_payload(local_id=local_id, op_id=f"op-{local_id}", device_id="device-ensayes"), headers=auth("tecnico_laboratorio") | {"Idempotency-Key": f"device-ensayes:{local_id}"})
    assert resp.status_code == 200
    return resp.json()["results"][0]["server_id"]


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