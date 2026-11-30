"""CU-12 — Generar Nuevo Usuario (H0001)."""

import pytest
from sqlalchemy import select

from app.core import mensajes
from app.db import get_engine
from app.models import EstadoUsuario, Usuario
from tests.conftest import PASSWORD


def _usuario(email: str) -> Usuario | None:
    from sqlalchemy.orm import Session

    with Session(get_engine()) as s:
        return s.scalar(select(Usuario).where(Usuario.email == email))


def test_registro_ok_crea_pendiente_y_envia_enlace(flujo, mailer):
    r = flujo.registrar()
    assert r.status_code == 201
    assert r.json() == {"mensaje": mensajes.REGISTRO_OK, "correo_enviado": True}

    u = _usuario("ana@example.com")
    assert u is not None
    assert u.estado == EstadoUsuario.PENDIENTE_VALIDACION
    assert u.password_hash.startswith("$argon2id$")
    assert PASSWORD not in u.password_hash
    assert "http://fluxus.test/activar?token=" in mailer.ultimo("ana@example.com").texto


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("email", "no-es-un-correo"),
        ("password", "corta1A"),  # menos de 8
        ("password", "sinnumeros"),
        ("password", "sinmayuscula1"),
        ("password", "SINMINUSCULA1"),
        ("nombre", "   "),
    ],
)
def test_a1_datos_invalidos(flujo, campo, valor):
    datos = {
        "nombre": "Ana",
        "email": "ana@example.com",
        "password": PASSWORD,
        "password_confirmacion": PASSWORD,
        campo: valor,
    }
    if campo == "password":
        datos["password_confirmacion"] = valor
    r = flujo.client.post("/api/auth/registro", json=datos)
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.REGISTRO_DATOS_INVALIDOS


def test_a1_contrasenas_no_coinciden(flujo):
    r = flujo.registrar(password_confirmacion="Otra12345")
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.REGISTRO_DATOS_INVALIDOS


def test_a1_campo_faltante_usa_mensaje_del_cu(flujo):
    r = flujo.client.post("/api/auth/registro", json={"email": "ana@example.com"})
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.REGISTRO_DATOS_INVALIDOS
    assert PASSWORD not in r.text


def test_a2_email_existente_incluso_con_mayusculas(flujo):
    assert flujo.registrar().status_code == 201
    r = flujo.registrar(email="ANA@Example.com")
    assert r.status_code == 409
    assert r.json()["mensaje"] == mensajes.REGISTRO_EMAIL_EXISTENTE


def test_a3_falla_el_correo_la_cuenta_queda_y_se_puede_reenviar(flujo, mailer):
    mailer.fallar = True
    r = flujo.registrar()
    assert r.status_code == 201
    assert r.json() == {"mensaje": mensajes.REGISTRO_ERROR_CORREO, "correo_enviado": False}
    assert _usuario("ana@example.com") is not None

    mailer.fallar = False
    r = flujo.client.post("/api/auth/registro/reenviar", json={"email": "ana@example.com"})
    assert r.status_code == 202
    assert flujo.activar().status_code == 200


def test_activacion_ok(flujo):
    flujo.registrar()
    r = flujo.activar()
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.ACTIVACION_OK
    assert _usuario("ana@example.com").estado == EstadoUsuario.ACTIVO


def test_activacion_vence_a_las_24_horas(flujo, clock):
    flujo.registrar()
    clock.advance(hours=24)
    r = flujo.activar()
    assert r.status_code == 410
    assert r.json()["mensaje"] == mensajes.ACTIVACION_VENCIDA
    assert _usuario("ana@example.com").estado == EstadoUsuario.PENDIENTE_VALIDACION


def test_activacion_justo_antes_de_vencer(flujo, clock):
    flujo.registrar()
    clock.advance(hours=23, minutes=59)
    assert flujo.activar().status_code == 200


def test_enlace_de_un_solo_uso(flujo):
    flujo.registrar()
    assert flujo.activar().status_code == 200
    r = flujo.activar()
    assert r.status_code == 400
    assert r.json()["mensaje"] == mensajes.ACTIVACION_INVALIDA


def test_enlace_invalido(flujo):
    r = flujo.client.post("/api/auth/activar", json={"token": "no-existe"})
    assert r.status_code == 400


def test_reenvio_invalida_el_enlace_anterior(flujo, mailer):
    flujo.registrar()
    viejo = mailer.token_activacion("ana@example.com")
    flujo.client.post("/api/auth/registro/reenviar", json={"email": "ana@example.com"})
    assert flujo.client.post("/api/auth/activar", json={"token": viejo}).status_code == 400
    assert flujo.activar().status_code == 200


def test_reenvio_no_revela_si_el_correo_existe(flujo, mailer):
    r = flujo.client.post("/api/auth/registro/reenviar", json={"email": "nadie@example.com"})
    assert r.status_code == 202
    assert r.json()["mensaje"] == mensajes.REENVIO_OK
    assert mailer.enviados == []
