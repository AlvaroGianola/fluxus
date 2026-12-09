"""Sesión: JWT de acceso, refresh rotativo con detección de reúso, logout y RBAC."""

import uuid
from typing import Annotated

from fastapi import Depends
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.models import EstadoUsuario, Rol, Usuario
from app.security.deps import require_roles
from app.security.tokens import crear_access_token

CSRF = {"X-Requested-With": "fluxus"}


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_me_con_token_valido(flujo):
    sesion = flujo.sesion()
    r = flujo.client.get("/api/me", headers=_auth(sesion["access_token"]))
    assert r.status_code == 200
    assert r.json()["email"] == "ana@example.com"
    assert r.json()["rol"] == "USUARIO"
    assert "password_hash" not in r.json()


def test_me_sin_token(client):
    r = client.get("/api/me")
    assert r.status_code == 401
    assert r.json()["mensaje"] == mensajes.NO_AUTENTICADO
    assert r.headers["WWW-Authenticate"] == "Bearer"


def test_me_con_token_manipulado(flujo):
    token = flujo.sesion()["access_token"]
    r = flujo.client.get("/api/me", headers=_auth(token[:-2] + "xx"))
    assert r.status_code == 401


def test_access_token_vence_a_los_15_minutos(flujo, clock):
    token = flujo.sesion()["access_token"]
    clock.advance(minutes=14, seconds=59)
    assert flujo.client.get("/api/me", headers=_auth(token)).status_code == 200
    clock.advance(seconds=1)
    r = flujo.client.get("/api/me", headers=_auth(token))
    assert r.status_code == 401
    assert r.json()["mensaje"] == mensajes.SESION_INVALIDA


def test_token_de_usuario_suspendido_no_sirve(flujo):
    token = flujo.sesion()["access_token"]
    with Session(get_engine()) as s:
        s.execute(update(Usuario).values(estado=EstadoUsuario.SUSPENDIDO.value))
        s.commit()
    assert flujo.client.get("/api/me", headers=_auth(token)).status_code == 401


def test_rbac_rol_no_permitido(flujo):
    """require_roles usa el rol guardado en la base (no el del token)."""
    token = flujo.sesion()["access_token"]
    app = flujo.client.app

    @app.get("/api/solo-demo")
    def solo_demo(_u: Annotated[Usuario, Depends(require_roles(Rol.DEMO))]) -> dict:
        return {"ok": True}

    r = flujo.client.get("/api/solo-demo", headers=_auth(token))
    assert r.status_code == 403
    assert r.json()["mensaje"] == mensajes.SIN_PERMISO


def test_rbac_rol_permitido(flujo):
    token = flujo.sesion()["access_token"]
    app = flujo.client.app

    @app.get("/api/solo-usuario")
    def solo_usuario(_u: Annotated[Usuario, Depends(require_roles(Rol.USUARIO))]) -> dict:
        return {"ok": True}

    assert flujo.client.get("/api/solo-usuario", headers=_auth(token)).status_code == 200


def test_token_de_usuario_inexistente(client, clock):
    token, _ = crear_access_token(uuid.uuid4(), "USUARIO", clock.now())
    assert client.get("/api/me", headers=_auth(token)).status_code == 401


def test_refresh_rota_el_token(flujo):
    flujo.sesion()
    viejo = flujo.client.cookies.get("fluxus_refresh")
    r = flujo.client.post("/api/auth/refresh", headers=CSRF)
    assert r.status_code == 200
    nuevo = flujo.client.cookies.get("fluxus_refresh")
    assert nuevo and nuevo != viejo
    assert flujo.client.get("/api/me", headers=_auth(r.json()["access_token"])).status_code == 200


def test_refresh_sin_cabecera_csrf(flujo):
    flujo.sesion()
    r = flujo.client.post("/api/auth/refresh")
    assert r.status_code == 403


def test_refresh_sin_cookie(client):
    r = client.post("/api/auth/refresh", headers=CSRF)
    assert r.status_code == 401


def test_reuso_de_refresh_revoca_toda_la_sesion(flujo, clock):
    flujo.sesion()
    robado = flujo.client.cookies.get("fluxus_refresh")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 200
    legitimo = flujo.client.cookies.get("fluxus_refresh")

    clock.advance(seconds=21)  # fuera de la ventana de gracia (Fase 9)
    # El atacante usa el token viejo: se detecta el reúso.
    flujo.client.cookies.set("fluxus_refresh", robado, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401

    # Y el usuario legítimo también pierde la sesión (familia revocada).
    flujo.client.cookies.set("fluxus_refresh", legitimo, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_refresh_vence_a_los_7_dias(flujo, clock):
    flujo.sesion()
    clock.advance(days=7)
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_logout_revoca_el_refresh(flujo):
    flujo.sesion()
    token = flujo.client.cookies.get("fluxus_refresh")
    r = flujo.client.post("/api/auth/logout", headers=CSRF)
    assert r.status_code == 204
    flujo.client.cookies.set("fluxus_refresh", token, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_cookie_de_refresh_es_segura(flujo):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    r = flujo.verificar(desafio, flujo.mailer.codigo_otp("ana@example.com"))
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/auth" in cookie
