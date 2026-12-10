"""Controles transversales: auditoría sin datos sensibles, rate limiting, docs y limpieza."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.rate_limit import limiter
from app.db import get_engine
from app.jobs import worker
from app.models import Auditoria, CodigoOtp, SesionRefresh, TokenVerificacion
from app.services.auditoria import sanitizar
from tests.conftest import PASSWORD

EMAIL = "ana@example.com"


def _auditoria() -> list[Auditoria]:
    with Session(get_engine()) as s:
        return list(s.scalars(select(Auditoria).order_by(Auditoria.fecha)))


def test_auditoria_registra_el_flujo_completo(flujo):
    flujo.sesion()
    flujo.login(password="Incorrecta1")
    acciones = [a.accion for a in _auditoria()]
    for esperada in ("REGISTRO", "ACTIVACION", "LOGIN_OK", "LOGIN_FALLIDO"):
        assert esperada in acciones
    assert all(a.ip for a in _auditoria())


def test_auditoria_registra_bloqueo(flujo):
    flujo.usuario_activo()
    for _ in range(5):
        flujo.login(password="Incorrecta1")
    assert "BLOQUEO" in [a.accion for a in _auditoria()]


def test_auditoria_sin_datos_sensibles(flujo, mailer):
    flujo.sesion()
    flujo.login(password="Incorrecta1")
    codigo = mailer.codigo_otp(EMAIL)
    token = flujo.client.cookies.get("fluxus_refresh")
    volcado = " ".join(f"{a.accion} {a.entidad} {a.detalle} {a.ip}" for a in _auditoria())
    for sensible in (PASSWORD, "Incorrecta1", EMAIL, codigo, token):
        assert sensible not in volcado


def test_sanitizar_descarta_claves_no_permitidas():
    assert sanitizar({"password": "x", "email": "a@b.c", "intentos": 3}) == {"intentos": 3}
    assert sanitizar({"token": "abc"}) is None


def test_base_no_guarda_secretos_en_claro(flujo, mailer):
    flujo.sesion()
    codigo = mailer.codigo_otp(EMAIL)
    token = flujo.client.cookies.get("fluxus_refresh")
    with Session(get_engine()) as s:
        hashes = [o.codigo_hash for o in s.scalars(select(CodigoOtp))]
        hashes += [r.token_hash for r in s.scalars(select(SesionRefresh))]
    assert codigo not in hashes
    assert token not in hashes


@pytest.fixture
def rate_limit_activo():
    limiter.reset()
    limiter.enabled = True
    yield
    limiter.enabled = False
    limiter.reset()


def test_rate_limit_en_login(client, rate_limit_activo):
    datos = {"email": "nadie@example.com", "password": "x"}
    codigos = [client.post("/api/auth/login", json=datos).status_code for _ in range(11)]
    assert codigos[:10] == [401] * 10
    assert codigos[10] == 429


def test_docs_apagadas_fuera_de_dev(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setenv("APP_ENV", "oracle")
    # Lo mínimo que exige la configuración de producción (Fase 10)
    monkeypatch.setenv("APP_PUBLIC_URL", "https://fluxus.test")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as c:
            assert c.get("/api/docs").status_code == 404
            assert c.get("/api/openapi.json").status_code == 404
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_limpieza_borra_tokens_viejos(flujo, clock, monkeypatch):
    flujo.sesion()
    monkeypatch.setattr(worker, "get_clock", lambda: clock)
    clock.advance(days=9)  # el refresh vence a los 7 días + 1 de margen
    borrados = worker.limpiar_tokens()
    assert borrados["sesion_refresh"] >= 1
    with Session(get_engine()) as s:
        assert s.scalars(select(TokenVerificacion)).first() is None
        assert s.scalars(select(CodigoOtp)).first() is None
