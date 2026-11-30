"""CU-16 recuperar contraseña, CU-17 cambiarla, CU-18 perfil y reenvío de código (CU-13)."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.models import Auditoria, EstadoUsuario, Usuario
from tests.conftest import PASSWORD

EMAIL = "ana@example.com"
NUEVA = "OtraSegura9"
CSRF = {"X-Requested-With": "fluxus"}


def _token_recuperacion(mailer) -> str:
    texto = mailer.ultimo(EMAIL).texto
    m = re.search(r"/restablecer\?token=([\w-]+)", texto)
    assert m, texto
    return m.group(1)


def _restablecer(client, token, password=NUEVA, confirmacion=None):
    return client.post(
        "/api/auth/recuperar/confirmar",
        json={
            "token": token,
            "password": password,
            "password_confirmacion": confirmacion or password,
        },
    )


def _usuario() -> Usuario:
    with Session(get_engine()) as s:
        return s.scalar(select(Usuario).where(Usuario.email == EMAIL))


# ------------------------------------------------------------------ CU-16
def test_recuperar_y_restablecer(flujo, mailer):
    flujo.usuario_activo()
    r = flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    assert r.status_code == 202
    assert r.json()["mensaje"] == mensajes.RECUPERACION_SOLICITADA
    assert "restablec" in mailer.ultimo(EMAIL).asunto

    r = _restablecer(flujo.client, _token_recuperacion(mailer))
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.RECUPERACION_OK
    assert flujo.login(password=PASSWORD).status_code == 401
    assert flujo.login(password=NUEVA).status_code == 200


def test_recuperar_no_revela_si_el_correo_existe(flujo, mailer):
    r = flujo.client.post("/api/auth/recuperar", json={"email": "nadie@example.com"})
    assert r.status_code == 202
    assert r.json()["mensaje"] == mensajes.RECUPERACION_SOLICITADA
    assert mailer.enviados == []


def test_enlace_vence_a_los_30_minutos(flujo, mailer, clock):
    flujo.usuario_activo()
    flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    clock.advance(minutes=30)
    r = _restablecer(flujo.client, _token_recuperacion(mailer))
    assert r.status_code == 410
    assert r.json()["mensaje"] == mensajes.RECUPERACION_VENCIDA


def test_enlace_de_un_solo_uso_y_el_nuevo_anula_el_anterior(flujo, mailer):
    flujo.usuario_activo()
    flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    viejo = _token_recuperacion(mailer)
    flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    nuevo = _token_recuperacion(mailer)
    assert _restablecer(flujo.client, viejo).status_code == 400
    assert _restablecer(flujo.client, nuevo).status_code == 200
    r = _restablecer(flujo.client, nuevo, "Tercera123")
    assert r.status_code == 400
    assert r.json()["mensaje"] == mensajes.RECUPERACION_INVALIDA


def test_el_enlace_de_activacion_no_sirve_para_restablecer(flujo, mailer):
    flujo.registrar()
    token_activacion = mailer.token_activacion(EMAIL)
    assert _restablecer(flujo.client, token_activacion).status_code == 400


def test_restablecer_valida_la_politica(flujo, mailer):
    flujo.usuario_activo()
    flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    token = _token_recuperacion(mailer)
    for pwd, conf in (("debil", "debil"), (NUEVA, "Distinta123")):
        r = _restablecer(flujo.client, token, pwd, conf)
        assert r.status_code == 422
        assert r.json()["mensaje"] == mensajes.PASSWORD_NO_CUMPLE
    assert _restablecer(flujo.client, token).status_code == 200  # el token sigue válido


def test_restablecer_levanta_el_bloqueo_y_cierra_sesiones(flujo, mailer):
    flujo.sesion()
    for _ in range(5):
        flujo.login(password="Incorrecta1")
    assert flujo.login().status_code == 423
    flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    assert _restablecer(flujo.client, _token_recuperacion(mailer)).status_code == 200
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401
    assert flujo.login(password=NUEVA).status_code == 200


def test_restablecer_activa_una_cuenta_pendiente(flujo, mailer):
    flujo.registrar()
    flujo.client.post("/api/auth/recuperar", json={"email": EMAIL})
    assert _restablecer(flujo.client, _token_recuperacion(mailer)).status_code == 200
    assert _usuario().estado == EstadoUsuario.ACTIVO


# ------------------------------------------------------------------ CU-17
def _cambiar(api, actual=PASSWORD, nueva=NUEVA, confirmacion=None):
    return api.client.post(
        "/api/auth/password",
        json={"actual": actual, "nueva": nueva, "confirmacion": confirmacion or nueva},
        headers=api.headers,
    )


def test_cambiar_password(api, flujo):
    r = _cambiar(api)
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.PASSWORD_CAMBIADA
    assert flujo.login(password=NUEVA).status_code == 200


def test_cambiar_password_conserva_la_sesion_actual(api):
    _cambiar(api)
    assert api.client.post("/api/auth/refresh", headers=CSRF).status_code == 200


def test_cambiar_password_cierra_las_otras_sesiones(api, flujo):
    otra = api.client.cookies.get("fluxus_refresh")
    # Segunda sesión del mismo usuario (otro dispositivo).
    desafio = flujo.login().json()["desafio_id"]
    flujo.verificar(desafio, flujo.mailer.codigo_otp(EMAIL))
    actual = api.client.cookies.get("fluxus_refresh")
    assert actual != otra
    _cambiar(api)
    api.client.cookies.set("fluxus_refresh", otra, path="/api/auth")
    assert api.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_cambiar_password_actual_incorrecta(api):
    r = _cambiar(api, actual="Incorrecta1")
    assert r.status_code == 400
    assert r.json()["mensaje"] == mensajes.PASSWORD_ACTUAL_INCORRECTA


def test_cambiar_password_politica_y_distinta(api):
    assert _cambiar(api, nueva="debil").json()["mensaje"] == mensajes.PASSWORD_NO_CUMPLE
    assert _cambiar(api, nueva=PASSWORD).json()["mensaje"] == mensajes.PASSWORD_IGUAL


def test_cambiar_password_requiere_sesion(client):
    r = client.post("/api/auth/password", json={"actual": "a", "nueva": "b", "confirmacion": "b"})
    assert r.status_code == 401


# ------------------------------------------------------------------ CU-18
def test_actualizar_nombre(api):
    r = api.patch("/me", {"nombre": "  Ana María  "})
    assert r.status_code == 200
    assert r.json()["usuario"]["nombre"] == "Ana María"
    assert api.get("/me").json()["nombre"] == "Ana María"


def test_actualizar_nombre_invalido(api):
    assert api.patch("/me", {"nombre": "   "}).status_code == 422


# ------------------------------------------------------------------ CU-13 reenviar código
def test_reenviar_codigo(flujo, mailer):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    viejo = mailer.codigo_otp(EMAIL)
    r = flujo.client.post("/api/auth/login/reenviar", json={"desafio_id": desafio})
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.OTP_REENVIADO
    nuevo = mailer.codigo_otp(EMAIL)
    if nuevo != viejo:  # (1 en un millón de que coincidan)
        assert flujo.verificar(desafio, viejo).status_code == 401
    assert flujo.verificar(desafio, nuevo).status_code == 200


def test_reenviar_codigo_tiene_limite(flujo):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    for _ in range(3):
        assert (
            flujo.client.post("/api/auth/login/reenviar", json={"desafio_id": desafio}).status_code
            == 200
        )
    r = flujo.client.post("/api/auth/login/reenviar", json={"desafio_id": desafio})
    assert r.status_code == 429
    assert r.json()["mensaje"] == mensajes.OTP_LIMITE_REENVIOS


def test_reenviar_desafio_inexistente(client):
    r = client.post(
        "/api/auth/login/reenviar", json={"desafio_id": "00000000-0000-0000-0000-000000000000"}
    )
    assert r.status_code == 401


def test_auditoria_de_cuenta_sin_datos_sensibles(api, mailer):
    _cambiar(api)
    api.client.post("/api/auth/recuperar", json={"email": EMAIL})
    with Session(get_engine()) as s:
        filas = list(s.scalars(select(Auditoria)))
    acciones = {a.accion for a in filas}
    assert {"PASSWORD_CAMBIADA", "RECUPERACION_SOLICITADA"} <= acciones
    volcado = " ".join(str(a.detalle) for a in filas)
    for sensible in (PASSWORD, NUEVA, EMAIL, _token_recuperacion(mailer)):
        assert sensible not in volcado
