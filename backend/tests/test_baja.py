"""CU-15 — Eliminar Usuario: curso normal y alternativos A1 a A6 (Fase 8, ADR-0018)."""

import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import Base, get_engine
from app.models import Auditoria, Rol, Usuario
from app.services import baja
from tests.conftest import PASSWORD


def _solicitar(api, password=PASSWORD):
    return api.post("/me/baja", {"password": password})


def _confirmar(api, desafio_id, codigo):
    return api.post("/me/baja/confirmar", {"desafio_id": desafio_id, "codigo": codigo})


def _filas_del_usuario(usuario_id: uuid.UUID) -> dict[str, int]:
    """Cuenta las filas que quedan del usuario en cada tabla con usuario_id."""
    conteo = {}
    with get_engine().connect() as conn:
        for tabla in Base.metadata.sorted_tables:
            if "usuario_id" in tabla.c:
                n = conn.execute(
                    select(func.count()).select_from(tabla).where(tabla.c.usuario_id == usuario_id)
                ).scalar_one()
                if n:
                    conteo[tabla.name] = n
        n = conn.execute(
            text("SELECT count(*) FROM usuario WHERE id = :id"), {"id": usuario_id}
        ).scalar_one()
        if n:
            conteo["usuario"] = n
    return conteo


@pytest.fixture
def con_datos(api):
    """Ana con cuenta, movimientos, regla y escenario."""
    cuenta = api.cuenta("Banco")
    api.mov("INGRESO", cuenta["id"], "100000", descripcion="Sueldo")
    api.mov("GASTO", cuenta["id"], "2500", descripcion="Farmacia")
    api.post(
        "/reglas",
        {
            "nombre": "Farmacia",
            "condiciones": {"palabras": ["farmacia"]},
            "categoria_id": api.categoria("Salud"),
        },
    )
    api.post(
        "/escenarios",
        {
            "nombre": "Viaje",
            "moneda": "ARS",
            "movimientos": [{"fecha": "2027-02-01", "monto": "1000"}],
        },
    )
    return uuid.UUID(api.get("/me").json()["id"])


# ---------------------------------------------------------------- curso normal
def test_baja_completa_borra_todo_y_anonimiza_la_auditoria(api, flujo, mailer, con_datos):
    uid = con_datos
    assert _filas_del_usuario(uid)  # hay datos antes

    r = _solicitar(api)
    assert r.status_code == 200, r.text
    assert r.json()["mensaje"] == mensajes.BAJA_CODIGO_ENVIADO
    correo = mailer.ultimo("ana@example.com")
    assert "eliminar tu cuenta" in correo.asunto
    codigo = mailer.codigo_otp("ana@example.com")

    r = _confirmar(api, r.json()["desafio_id"], codigo)
    assert r.status_code == 200, r.text
    assert r.json()["mensaje"] == mensajes.BAJA_OK
    assert "fluxus_refresh=" in r.headers["set-cookie"]  # se borra la cookie de sesión

    # Paso 12: correo de despedida con el texto del TP.
    despedida = mailer.ultimo("ana@example.com")
    assert mensajes.BAJA_OK in despedida.texto

    # Paso 10: no queda ninguna fila del usuario.
    assert _filas_del_usuario(uid) == {}
    # La auditoría se conserva, pero sin nada que identifique al usuario.
    with Session(get_engine()) as s:
        filas = list(s.scalars(select(Auditoria)))
        assert filas
        assert all(a.usuario_id is None and a.entidad_id != uid for a in filas)
        assert all(a.ip is None for a in filas)
        assert any(a.accion == "BAJA_USUARIO" for a in filas)

    # Paso 11: el token de acceso deja de servir.
    assert api.get("/me").status_code == 401
    # El correo queda libre para registrarse de nuevo en el momento.
    assert flujo.registrar("ana@example.com").status_code == 201


def test_la_auditoria_de_otros_usuarios_no_se_toca(api, otro, mailer):
    beto_id = uuid.UUID(otro.get("/me").json()["id"])
    r = _solicitar(api)
    _confirmar(api, r.json()["desafio_id"], mailer.codigo_otp("ana@example.com"))
    with Session(get_engine()) as s:
        assert s.scalar(select(func.count()).where(Auditoria.usuario_id == beto_id)) > 0
    assert otro.get("/me").status_code == 200


# ---------------------------------------------------------------- A1
def test_a1_sin_confirmar_no_cambia_nada(api, con_datos):
    """Cancelar (paso 4) no llama a la API: la cuenta sigue intacta."""
    antes = _filas_del_usuario(con_datos)
    assert api.get("/me").status_code == 200
    assert _filas_del_usuario(con_datos) == antes


# ---------------------------------------------------------------- A2
def test_a2_password_incorrecta_y_bloqueo(api, flujo, clock, mailer):
    for _ in range(baja.MAX_INTENTOS_PASSWORD - 1):
        r = _solicitar(api, "Incorrecta1")
        assert r.status_code == 400
        assert r.json()["mensaje"] == mensajes.BAJA_PASSWORD_INCORRECTA
    r = _solicitar(api, "Incorrecta1")
    assert r.status_code == 423
    assert r.json()["mensaje"] == mensajes.BAJA_BLOQUEADA
    # Bloqueado incluso con la contraseña correcta, sin enviar correo.
    enviados = len(mailer.enviados)
    assert _solicitar(api).status_code == 423
    assert len(mailer.enviados) == enviados
    # El bloqueo de la baja no bloquea el resto de la app.
    assert api.get("/me").status_code == 200
    # A los 15 minutos se puede de nuevo.
    clock.advance(minutes=15, seconds=1)
    # (el token de acceso dura 15 minutos: se inicia sesión de nuevo)
    r = flujo.login()
    sesion = flujo.verificar(r.json()["desafio_id"], mailer.codigo_otp("ana@example.com")).json()
    api.headers["Authorization"] = f"Bearer {sesion['access_token']}"
    assert _solicitar(api).status_code == 200


def test_a2_el_bloqueo_de_la_baja_no_bloquea_el_login(api, flujo, mailer):
    for _ in range(baja.MAX_INTENTOS_PASSWORD):
        _solicitar(api, "Incorrecta1")
    r = flujo.login()
    assert r.status_code == 200, r.text


# ---------------------------------------------------------------- A3
def test_a3_codigo_invalido_y_tope_de_intentos(api, mailer, con_datos):
    desafio = _solicitar(api).json()["desafio_id"]
    codigo = mailer.codigo_otp("ana@example.com")
    incorrecto = "000000" if codigo != "000000" else "111111"
    for _ in range(baja.MAX_INTENTOS_CODIGO):
        r = _confirmar(api, desafio, incorrecto)
        assert r.status_code == 400
        assert r.json()["mensaje"] == mensajes.BAJA_CODIGO_INVALIDO
    # A los 5 intentos el desafío ya no sirve, ni con el código correcto.
    assert _confirmar(api, desafio, codigo).status_code == 400
    assert _filas_del_usuario(con_datos)


def test_a3_reenviar_codigo(api, mailer):
    desafio = _solicitar(api).json()["desafio_id"]
    viejo = mailer.codigo_otp("ana@example.com")
    r = api.post("/me/baja/reenviar", {"desafio_id": desafio})
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.BAJA_CODIGO_REENVIADO
    nuevo = mailer.codigo_otp("ana@example.com")
    if nuevo != viejo:
        assert _confirmar(api, desafio, viejo).status_code == 400
    assert _confirmar(api, desafio, nuevo).status_code == 200


def test_el_codigo_del_login_no_sirve_para_la_baja_ni_al_reves(api, flujo, mailer):
    desafio_baja = _solicitar(api).json()["desafio_id"]
    codigo_baja = mailer.codigo_otp("ana@example.com")
    # Un desafío de baja no inicia sesión...
    assert flujo.verificar(desafio_baja, codigo_baja).status_code == 401
    # ...y uno de login no confirma la baja.
    r = flujo.login()
    desafio_login = r.json()["desafio_id"]
    codigo_login = mailer.codigo_otp("ana@example.com")
    assert _confirmar(api, desafio_login, codigo_login).status_code == 400
    # Pedir un login no invalida la baja en curso.
    assert _confirmar(api, desafio_baja, codigo_baja).status_code == 200


def test_el_desafio_es_del_usuario(api, otro, mailer):
    desafio = _solicitar(api).json()["desafio_id"]
    codigo = mailer.codigo_otp("ana@example.com")
    assert _confirmar(otro, desafio, codigo).status_code == 400
    assert otro.get("/me").status_code == 200
    assert api.get("/me").status_code == 200


# ---------------------------------------------------------------- A4
def test_a4_codigo_expirado_se_reenvia(api, clock, mailer):
    desafio = _solicitar(api).json()["desafio_id"]
    viejo = mailer.codigo_otp("ana@example.com")
    enviados = len(mailer.enviados)
    clock.advance(minutes=10, seconds=1)
    r = _confirmar(api, desafio, viejo)
    assert r.status_code == 410
    assert r.json()["mensaje"] == mensajes.BAJA_CODIGO_EXPIRADO
    assert len(mailer.enviados) == enviados + 1
    # El flujo vuelve al paso 8 con el código nuevo.
    assert _confirmar(api, desafio, mailer.codigo_otp("ana@example.com")).status_code == 200


# ---------------------------------------------------------------- A5
def test_a5_error_en_el_borrado_no_deja_cambios_parciales(api, mailer, con_datos, monkeypatch):
    desafio = _solicitar(api).json()["desafio_id"]
    codigo = mailer.codigo_otp("ana@example.com")
    antes = _filas_del_usuario(con_datos)
    original = baja.borrar_usuario

    def falla(session, usuario_id, **kw):
        original(session, usuario_id, **kw)
        raise SQLAlchemyError("falla simulada")

    monkeypatch.setattr(baja, "borrar_usuario", falla)
    r = _confirmar(api, desafio, codigo)
    assert r.status_code == 500
    assert r.json()["mensaje"] == mensajes.BAJA_ERROR
    assert _filas_del_usuario(con_datos) == antes
    with Session(get_engine()) as s:
        assert s.scalar(select(func.count()).where(Auditoria.usuario_id == con_datos)) > 0


# ---------------------------------------------------------------- A6
def test_a6_error_al_enviar_el_codigo(api, mailer):
    mailer.fallar = True
    r = _solicitar(api)
    assert r.status_code == 503
    assert r.json()["mensaje"] == mensajes.BAJA_ERROR_CORREO
    desafio = r.json()["desafio_id"]
    # El usuario puede pedir el reenvío cuando el correo vuelve.
    mailer.fallar = False
    assert api.post("/me/baja/reenviar", {"desafio_id": desafio}).status_code == 200
    assert _confirmar(api, desafio, mailer.codigo_otp("ana@example.com")).status_code == 200


def test_si_falla_el_correo_de_despedida_la_baja_igual_se_hace(api, mailer, con_datos):
    desafio = _solicitar(api).json()["desafio_id"]
    codigo = mailer.codigo_otp("ana@example.com")
    mailer.fallar = True
    assert _confirmar(api, desafio, codigo).status_code == 200
    assert _filas_del_usuario(con_datos) == {}


# ---------------------------------------------------------------- otros
def test_la_cuenta_demo_no_se_puede_eliminar(api):
    with Session(get_engine()) as s:
        s.execute(Usuario.__table__.update().values(rol=Rol.DEMO.value))
        s.commit()
    r = _solicitar(api)
    assert r.status_code == 403
    assert r.json()["mensaje"] == mensajes.BAJA_NO_DISPONIBLE_DEMO


def test_sin_sesion_no_se_puede_pedir_la_baja(client):
    assert client.post("/api/me/baja", json={"password": PASSWORD}).status_code == 401


def test_la_auditoria_registra_la_baja_sin_datos_sensibles(api, mailer):
    r = _solicitar(api)
    _confirmar(api, r.json()["desafio_id"], mailer.codigo_otp("ana@example.com"))
    with Session(get_engine()) as s:
        registro = s.scalar(select(Auditoria).where(Auditoria.accion == "BAJA_USUARIO"))
        assert registro is not None
        assert registro.usuario_id is None and registro.entidad_id is None and registro.ip is None
        assert registro.detalle == {"motivo": "usuario"}
