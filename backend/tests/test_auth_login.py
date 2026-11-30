"""CU-13 — Login de Usuario con segundo factor (H0002)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.models import Usuario
from tests.conftest import PASSWORD

EMAIL = "ana@example.com"


def _usuario() -> Usuario:
    with Session(get_engine()) as s:
        return s.scalar(select(Usuario).where(Usuario.email == EMAIL))


def _fallar_password(flujo, veces: int):
    r = None
    for _ in range(veces):
        r = flujo.login(password="Incorrecta1")
    return r


def test_login_completo_ok(flujo, mailer):
    flujo.usuario_activo()
    r = flujo.login()
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.LOGIN_CODIGO_ENVIADO
    codigo = mailer.codigo_otp(EMAIL)
    assert len(codigo) == 6 and codigo.isdigit()

    r = flujo.verificar(r.json()["desafio_id"], codigo)
    assert r.status_code == 200
    body = r.json()
    assert body["mensaje"] == mensajes.LOGIN_OK
    assert body["usuario"]["email"] == EMAIL
    assert body["access_token"]
    assert "fluxus_refresh" in r.cookies
    assert _usuario().ultimo_login is not None


def test_login_ignora_mayusculas_del_correo(flujo):
    flujo.usuario_activo()
    assert flujo.login(email="Ana@EXAMPLE.com").status_code == 200


def test_cuenta_pendiente_no_puede_iniciar_sesion(flujo, mailer):
    flujo.registrar()
    r = flujo.login()
    assert r.status_code == 403
    assert r.json()["mensaje"] == mensajes.LOGIN_CUENTA_NO_ACTIVADA


def test_cuenta_pendiente_con_password_incorrecta_no_revela_el_estado(flujo):
    flujo.registrar()
    r = flujo.login(password="Incorrecta1")
    assert r.status_code == 401
    assert r.json()["mensaje"] == mensajes.LOGIN_CREDENCIALES_INVALIDAS


def test_a1_credenciales_incorrectas_suma_intentos(flujo):
    flujo.usuario_activo()
    r = _fallar_password(flujo, 1)
    assert r.status_code == 401
    assert r.json()["mensaje"] == mensajes.LOGIN_CREDENCIALES_INVALIDAS
    assert _usuario().intentos_fallidos == 1


def test_a1_usuario_inexistente_mismo_mensaje(flujo):
    r = flujo.login(email="nadie@example.com")
    assert r.status_code == 401
    assert r.json()["mensaje"] == mensajes.LOGIN_CREDENCIALES_INVALIDAS


def test_a1_bloqueo_al_quinto_intento(flujo):
    flujo.usuario_activo()
    r = _fallar_password(flujo, 4)
    assert r.status_code == 401
    r = _fallar_password(flujo, 1)
    assert r.status_code == 423
    assert r.json()["mensaje"] == mensajes.LOGIN_BLOQUEADO
    assert int(r.headers["Retry-After"]) == 15 * 60


def test_bloqueado_rechaza_incluso_la_password_correcta(flujo, clock):
    flujo.usuario_activo()
    _fallar_password(flujo, 5)
    clock.advance(minutes=14, seconds=59)
    r = flujo.login()
    assert r.status_code == 423
    assert r.json()["mensaje"] == mensajes.LOGIN_BLOQUEADO


def test_desbloqueo_a_los_15_minutos_y_contador_reiniciado(flujo, clock):
    flujo.usuario_activo()
    _fallar_password(flujo, 5)
    clock.advance(minutes=15)
    assert flujo.login().status_code == 200
    assert _usuario().intentos_fallidos == 0


def test_tras_desbloqueo_un_fallo_no_vuelve_a_bloquear(flujo, clock):
    flujo.usuario_activo()
    _fallar_password(flujo, 5)
    clock.advance(minutes=15)
    assert _fallar_password(flujo, 1).status_code == 401


def test_a2_codigo_invalido(flujo):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    malo = "000000" if flujo.mailer.codigo_otp(EMAIL) != "000000" else "111111"
    r = flujo.verificar(desafio, malo)
    assert r.status_code == 401
    assert r.json()["mensaje"] == mensajes.OTP_INVALIDO
    # El usuario puede reintentar con el código correcto.
    assert flujo.verificar(desafio, flujo.mailer.codigo_otp(EMAIL)).status_code == 200


def test_a2_codigo_no_numerico(flujo):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    assert flujo.verificar(desafio, "abcdef").status_code == 401


def test_a2_fallos_de_otp_suman_al_mismo_contador_y_bloquean(flujo):
    flujo.usuario_activo()
    _fallar_password(flujo, 2)
    desafio = flujo.login().json()["desafio_id"]
    correcto = flujo.mailer.codigo_otp(EMAIL)
    malo = "000000" if correcto != "000000" else "111111"
    assert flujo.verificar(desafio, malo).status_code == 401
    assert flujo.verificar(desafio, malo).status_code == 401
    r = flujo.verificar(desafio, malo)  # quinto fallo
    assert r.status_code == 423
    assert r.json()["mensaje"] == mensajes.LOGIN_BLOQUEADO
    # El desafío quedó anulado: ni el código correcto sirve.
    assert flujo.verificar(desafio, correcto).status_code in (401, 423)


def test_a3_codigo_expirado_genera_y_envia_uno_nuevo(flujo, clock, mailer):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    viejo = mailer.codigo_otp(EMAIL)
    enviados_antes = len(mailer.enviados)

    clock.advance(minutes=10)
    r = flujo.verificar(desafio, viejo)
    assert r.status_code == 410
    assert r.json()["mensaje"] == mensajes.OTP_EXPIRADO
    assert r.json()["desafio_id"] == desafio
    assert len(mailer.enviados) == enviados_antes + 1

    nuevo = mailer.codigo_otp(EMAIL)
    assert flujo.verificar(desafio, nuevo).status_code == 200


def test_codigo_vigente_hasta_los_10_minutos(flujo, clock):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    clock.advance(minutes=9, seconds=59)
    assert flujo.verificar(desafio, flujo.mailer.codigo_otp(EMAIL)).status_code == 200


def test_codigo_de_un_solo_uso(flujo):
    flujo.usuario_activo()
    desafio = flujo.login().json()["desafio_id"]
    codigo = flujo.mailer.codigo_otp(EMAIL)
    assert flujo.verificar(desafio, codigo).status_code == 200
    assert flujo.verificar(desafio, codigo).status_code == 401


def test_nuevo_login_anula_el_desafio_anterior(flujo):
    flujo.usuario_activo()
    d1 = flujo.login().json()["desafio_id"]
    c1 = flujo.mailer.codigo_otp(EMAIL)
    flujo.login()
    assert flujo.verificar(d1, c1).status_code == 401


def test_desafio_inexistente(flujo):
    r = flujo.verificar("00000000-0000-0000-0000-000000000000", "123456")
    assert r.status_code == 401


def test_error_al_enviar_el_codigo(flujo, mailer):
    flujo.usuario_activo()
    mailer.fallar = True
    r = flujo.login()
    assert r.status_code == 503
    assert r.json()["mensaje"] == mensajes.LOGIN_ERROR_CORREO


def test_login_exitoso_reinicia_el_contador(flujo):
    flujo.usuario_activo()
    _fallar_password(flujo, 3)
    desafio = flujo.login().json()["desafio_id"]
    flujo.verificar(desafio, flujo.mailer.codigo_otp(EMAIL))
    assert _usuario().intentos_fallidos == 0
    assert PASSWORD  # (la contraseña nunca aparece en la base; ver test_seguridad)
