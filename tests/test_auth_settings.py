"""Pruebas de autenticación por token, cambio de contraseña y configuración del laboratorio."""

import pytest


def login(client, email="admin@lims.local", password="admin123"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_admin_con_password_inicial(client):
    resp = login(client)
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "admin@lims.local"
    assert body["user"]["rol"] == "administrador"
    assert body["user"]["must_change_password"] is True


def test_login_credenciales_invalidas(client):
    resp = login(client, password="incorrecta")
    assert resp.status_code == 401

    resp = login(client, email="noexiste@lims.local")
    assert resp.status_code == 401


def test_me_requiere_token_y_devuelve_usuario(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401

    token = login(client).json()["access_token"]
    resp = client.get("/api/auth/me", headers=bearer(token))
    assert resp.status_code == 200
    assert resp.json()["email"] == "admin@lims.local"


def test_cambio_de_password_y_relogin(client):
    token = login(client).json()["access_token"]

    resp = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin123", "new_password": "nueva-clave-123"},
        headers=bearer(token),
    )
    assert resp.status_code == 200

    resp = login(client, password="admin123")
    assert resp.status_code == 401

    resp = login(client, password="nueva-clave-123")
    assert resp.status_code == 200
    assert resp.json()["user"]["must_change_password"] is False


def test_change_password_valida_actual_y_longitud(client):
    token = login(client).json()["access_token"]

    resp = client.post(
        "/api/auth/change-password",
        json={"current_password": "mal", "new_password": "nueva-clave-123"},
        headers=bearer(token),
    )
    assert resp.status_code == 401

    resp = client.post(
        "/api/auth/change-password",
        json={"current_password": "admin123", "new_password": "corta"},
        headers=bearer(token),
    )
    assert resp.status_code == 422


def test_logout_invalida_sesion(client):
    token = login(client).json()["access_token"]
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 200

    resp = client.post("/api/auth/logout", headers=bearer(token))
    assert resp.status_code == 200
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_endpoint_protegido_sin_token_devuelve_401(client, monkeypatch):
    monkeypatch.setenv("LIMS_DEV_AUTH_HEADERS", "0")
    resp = client.post("/api/clientes", json={"razon_social": "Sin Token"})
    assert resp.status_code == 401


def test_sync_requiere_autenticacion(client, monkeypatch):
    monkeypatch.setenv("LIMS_DEV_AUTH_HEADERS", "0")
    resp = client.post("/api/sync/batches", json={"device_id": "x", "operations": []})
    assert resp.status_code == 401


def test_reset_password_admin(client):
    token = login(client).json()["access_token"]

    person = client.post(
        "/api/personal",
        json={"nombre": "Tecnico Nuevo", "rol": "tecnico_laboratorio", "email": "tecnico.nuevo@lims.local"},
        headers=bearer(token),
    ).json()

    resp = client.patch(f"/api/personal/{person['id']}/password", json={"password": "clave-tecnico-1"}, headers=bearer(token))
    assert resp.status_code == 200
    assert resp.json()["has_login"] is True

    resp = login(client, "tecnico.nuevo@lims.local", "clave-tecnico-1")
    assert resp.status_code == 200
    assert resp.json()["user"]["rol"] == "tecnico_laboratorio"


def test_reset_password_solo_administrador(client):
    jefatura = {"X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local"}
    forbidden = client.post(
        "/api/personal",
        json={"nombre": "Campo Uno", "rol": "laboratorista_campo", "email": "campo.uno@lims.local"},
        headers=jefatura,
    )
    assert forbidden.status_code == 403
    person = client.post(
        "/api/personal",
        json={"nombre": "Campo Uno", "rol": "laboratorista_campo", "email": "campo.uno@lims.local"},
        headers=bearer(login(client).json()["access_token"]),
    ).json()

    resp = client.patch(f"/api/personal/{person['id']}/password", json={"password": "clave-campo-1"}, headers=jefatura)
    assert resp.status_code == 403


def test_settings_lectura_y_edicion_por_admin(client):
    admin = bearer(login(client).json()["access_token"])

    resp = client.get("/api/settings")
    assert resp.status_code == 200
    body = resp.json()
    assert body["nombre"]

    resp = client.patch("/api/settings", json={"nombre": "Laboratorio QA", "emisor": "Ing. QA", "email": "lab@qa.local"}, headers=admin)
    assert resp.status_code == 200
    assert resp.json()["nombre"] == "Laboratorio QA"
    assert resp.json()["emisor"] == "Ing. QA"
    assert resp.json()["email"] == "lab@qa.local"


def test_settings_solo_administrador(client):
    jefatura = {"X-Role": "jefatura_laboratorio", "X-User-Email": "jefatura@lims.local"}
    resp = client.patch("/api/settings", json={"nombre": "Intento"}, headers=jefatura)
    assert resp.status_code == 403
