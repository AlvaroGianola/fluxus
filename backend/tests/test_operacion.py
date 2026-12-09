"""Fase 9 (ADR-0019): operación multiusuario. Cuotas, registro cerrado, rol ADMIN y
ventana de gracia del refresh. Solo datos sintéticos."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import mensajes
from app.db import get_engine
from app.models import Auditoria, SesionRefresh, Usuario
from app.scripts import crear_admin
from tests.conftest import PASSWORD, Api

CSRF = {"X-Requested-With": "fluxus"}


@pytest.fixture
def ajustes(monkeypatch):
    """Cambia valores de configuración solo para el test."""

    def poner(**valores):
        for k, v in valores.items():
            monkeypatch.setattr(get_settings(), k, v)

    return poner


def _promover(email: str) -> tuple[int, str]:
    with Session(get_engine()) as s:
        return crear_admin.promover(s, email)


@pytest.fixture
def admin(flujo, api) -> Api:
    """`api` es ana (usuaria común); el admin es carla."""
    flujo.usuario_activo("carla@example.com")
    assert _promover("carla@example.com")[0] == 0
    r = flujo.login("carla@example.com")
    r = flujo.verificar(r.json()["desafio_id"], flujo.mailer.codigo_otp("carla@example.com"))
    assert r.status_code == 200, r.text
    assert r.json()["usuario"]["rol"] == "ADMIN"
    return Api(flujo.client, {"Authorization": f"Bearer {r.json()['access_token']}"})


def _id(email: str) -> str:
    with Session(get_engine()) as s:
        return str(s.scalar(select(Usuario.id).where(Usuario.email == email)))


# ------------------------------------------------------------------ cuotas
def _cuota_excedida(r, recurso: str) -> None:
    assert r.status_code == 409, r.text
    assert r.json()["codigo"] == "CUOTA_EXCEDIDA" and r.json()["recurso"] == recurso


def test_cuota_de_cuentas(api, ajustes):
    ajustes(cuota_cuentas=2)
    api.cuenta("A")
    api.cuenta("B")
    r = api.post("/cuentas", {"alias": "C", "tipo": "CAJA_AHORRO", "moneda": "ARS"})
    _cuota_excedida(r, "cuentas")
    assert "2 cuentas" in r.json()["mensaje"]


def test_la_cuota_es_por_usuario(api, otro, ajustes):
    ajustes(cuota_cuentas=1)
    api.cuenta("A")
    otro.cuenta("A")  # beto tiene su propia cuota


def test_cuota_de_movimientos(api, ajustes):
    c = api.cuenta()
    ajustes(cuota_movimientos=2)
    assert api.mov("INGRESO", c["id"], 100).status_code == 201
    assert api.mov("GASTO", c["id"], 10).status_code == 201
    _cuota_excedida(api.mov("GASTO", c["id"], 10), "movimientos")


def test_importacion_que_no_entra_se_rechaza_entera(api, ajustes):
    c = api.cuenta()
    api.mov("INGRESO", c["id"], 100)
    ajustes(cuota_movimientos=3)
    csv = "Fecha;Descripción;Monto\n05/11/2026;A;-1\n06/11/2026;B;-2\n07/11/2026;C;-3\n"
    r = api.client.post(
        "/api/movimientos/importar",
        files={"archivo": ("d.csv", csv.encode())},
        data={"cuenta_id": c["id"], "filas": "2,3,4"},  # filas numeradas como en la planilla
        headers=api.headers,
    )
    _cuota_excedida(r, "movimientos")
    assert api.get("/movimientos").json()["total"] == 1  # no entró ninguna fila


def test_cuota_de_reglas(api, ajustes):
    ajustes(cuota_reglas=1)
    salud = api.categoria("Salud")
    regla = {"nombre": "r", "condiciones": {"palabras": ["uber"]}, "categoria_id": salud}
    assert api.post("/reglas", regla).status_code == 201
    _cuota_excedida(api.post("/reglas", {**regla, "nombre": "r2"}), "reglas")


def test_cuota_de_escenarios_no_cuenta_los_eliminados(api, ajustes):
    api.mov("INGRESO", api.cuenta()["id"], 100000)
    ajustes(cuota_escenarios=1)
    sim = {"nombre": "Notebook", "monto": "5000", "moneda": "ARS", "fecha": "2027-01-15"}
    r = api.post("/simulaciones", sim)
    assert r.status_code == 201, r.text
    _cuota_excedida(api.post("/simulaciones", sim), "escenarios")
    assert api.delete(f"/escenarios/{r.json()['escenario']['id']}").status_code in (200, 204)
    assert api.post("/simulaciones", sim).status_code == 201


# ------------------------------------------------------------------ registro cerrado
def test_config_publica(client):
    r = client.get("/api/config")
    assert r.status_code == 200
    assert r.json()["registro_abierto"] is True and r.json()["terminos_version"]


def test_registro_cerrado(flujo, ajustes):
    ajustes(registro_abierto=False)
    assert flujo.client.get("/api/config").json()["registro_abierto"] is False
    r = flujo.registrar("nuevo@example.com")
    assert r.status_code == 403
    assert r.json()["codigo"] == "REGISTRO_CERRADO"
    assert r.json()["mensaje"] == mensajes.REGISTRO_CERRADO
    assert flujo.mailer.enviados == []


def test_registro_cerrado_no_afecta_a_los_que_ya_tienen_cuenta(flujo, ajustes):
    flujo.usuario_activo()
    ajustes(registro_abierto=False)
    assert flujo.login().status_code == 200


# ------------------------------------------------------------------ rol ADMIN
ADMIN_GET = ["/admin/metricas", "/admin/usuarios"]


def test_un_usuario_comun_no_entra_al_panel(api):
    for ruta in ADMIN_GET:
        assert api.get(ruta).status_code == 403
    uid = _id("ana@example.com")
    assert api.post(f"/admin/usuarios/{uid}/suspender").status_code == 403
    assert api.post(f"/admin/usuarios/{uid}/reactivar").status_code == 403


def test_sin_sesion_es_401(client):
    assert client.get("/api/admin/metricas").status_code == 401


def test_metricas_agregadas_sin_datos_financieros(admin, api, otro):
    c = api.cuenta()
    api.mov("INGRESO", c["id"], 123456, descripcion="Sueldo secreto")
    r = admin.get("/admin/metricas")
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["usuarios"]["total"] == 3 and m["usuarios"]["por_estado"]["ACTIVO"] == 3
    assert m["usuarios"]["registros_7d"] == 3 and m["usuarios"]["activos_7d"] == 3
    assert m["totales"]["cuentas"] == 1 and m["totales"]["movimientos"] == 1
    assert m["cuotas"]["cuentas"] == 20 and m["base_bytes"] > 0
    assert "123456" not in r.text and "Sueldo" not in r.text


def test_listado_de_usuarios_con_busqueda_y_paginado(admin, api, otro):
    api.mov("INGRESO", api.cuenta()["id"], 999, descripcion="Algo privado")
    r = admin.get("/admin/usuarios", params={"limite": 2})
    assert r.status_code == 200
    assert r.json()["total"] == 3 and len(r.json()["items"]) == 2
    r = admin.get("/admin/usuarios", params={"q": "ANA@"})
    (ana,) = r.json()["items"]
    assert ana["email"] == "ana@example.com" and ana["estado"] == "ACTIVO"
    assert ana["cuentas"] == 1 and ana["movimientos"] == 1
    assert "999" not in r.text and "privado" not in r.text
    assert set(ana) == {
        "id", "nombre", "email", "rol", "estado", "fecha_registro", "ultimo_login",
        "cuentas", "movimientos", "reglas", "escenarios",
    }  # fmt: skip
    r = admin.get("/admin/usuarios", params={"estado": "SUSPENDIDO"})
    assert r.json()["total"] == 0
    assert admin.get("/admin/usuarios", params={"estado": "X"}).status_code == 422


def test_suspender_corta_todo_y_reactivar_lo_devuelve(admin, api, flujo, mailer):
    uid = _id("ana@example.com")
    r = admin.post(f"/admin/usuarios/{uid}/suspender")
    assert r.status_code == 200, r.text
    assert r.json() == {"mensaje": mensajes.ADMIN_SUSPENDIDO, "estado": "SUSPENDIDO"}
    assert "suspendida" in mailer.ultimo("ana@example.com").asunto

    assert api.get("/me").status_code == 401  # el access token ya no sirve
    with Session(get_engine()) as s:  # y no le queda ningún refresh vigente
        vigentes = s.scalars(
            select(SesionRefresh).where(
                SesionRefresh.usuario_id == uid, SesionRefresh.revocado_en.is_(None)
            )
        ).all()
        assert vigentes == []
        accion = s.scalar(select(Auditoria).where(Auditoria.accion == "USUARIO_SUSPENDIDO"))
        assert str(accion.entidad_id) == uid and accion.detalle == {"estado": "SUSPENDIDO"}
    assert flujo.login("ana@example.com").status_code != 200  # tampoco puede entrar

    r = admin.post(f"/admin/usuarios/{uid}/reactivar")
    assert r.status_code == 200 and r.json()["estado"] == "ACTIVO"
    assert "reactivada" in mailer.ultimo("ana@example.com").asunto
    assert flujo.login("ana@example.com", PASSWORD).status_code == 200


def test_suspension_bloquea_el_refresh(flujo, mailer):
    flujo.sesion("ana@example.com")  # deja la cookie de refresh de ana en el cliente
    cookie = flujo.client.cookies.get("fluxus_refresh")
    flujo.client.cookies.clear()
    flujo.usuario_activo("carla@example.com")
    _promover("carla@example.com")
    r = flujo.login("carla@example.com")
    r = flujo.verificar(r.json()["desafio_id"], mailer.codigo_otp("carla@example.com"))
    admin = Api(flujo.client, {"Authorization": f"Bearer {r.json()['access_token']}"})
    assert admin.post(f"/admin/usuarios/{_id('ana@example.com')}/suspender").status_code == 200
    flujo.client.cookies.set("fluxus_refresh", cookie, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_no_se_suspende_a_si_mismo_ni_a_otro_admin(admin, flujo):
    r = admin.post(f"/admin/usuarios/{_id('carla@example.com')}/suspender")
    assert r.status_code == 409 and r.json()["codigo"] == "NO_SUSPENDIBLE"
    flujo.usuario_activo("dani@example.com")
    _promover("dani@example.com")
    r = admin.post(f"/admin/usuarios/{_id('dani@example.com')}/suspender")
    assert r.status_code == 409 and r.json()["codigo"] == "NO_SUSPENDIBLE"


def test_estados_invalidos_y_usuario_inexistente(admin, api):
    uid = _id("ana@example.com")
    r = admin.post(f"/admin/usuarios/{uid}/reactivar")  # no está suspendida
    assert r.status_code == 409 and r.json()["codigo"] == "ESTADO_INVALIDO"
    assert admin.post(f"/admin/usuarios/{uid}/suspender").status_code == 200
    assert admin.post(f"/admin/usuarios/{uid}/suspender").status_code == 409
    falso = "00000000-0000-0000-0000-000000000000"
    assert admin.post(f"/admin/usuarios/{falso}/suspender").status_code == 404


def test_el_admin_tambien_usa_las_finanzas(admin):
    assert admin.cuenta()["alias"] == "Caja"


# ------------------------------------------------------------------ script crear_admin
def test_crear_admin_casos(flujo):
    assert _promover("nadie@example.com")[0] == 1
    flujo.registrar("pendiente@example.com")
    codigo, mensaje = _promover("pendiente@example.com")
    assert codigo == 1 and "PENDIENTE_VALIDACION" in mensaje
    flujo.usuario_activo("eva@example.com")
    assert _promover("  EVA@example.com ") == (0, "Listo: el usuario ahora es administrador.")
    assert _promover("eva@example.com") == (0, "El usuario ya era administrador.")
    with Session(get_engine()) as s:
        assert s.scalar(select(Usuario.rol).where(Usuario.email == "eva@example.com")) == "ADMIN"
        assert s.scalar(select(Auditoria).where(Auditoria.accion == "ROL_ADMIN_OTORGADO"))


def test_crear_admin_main(flujo, capsys):
    flujo.usuario_activo("eva@example.com")
    assert crear_admin.main(["--email", "eva@example.com"]) == 0
    assert "administrador" in capsys.readouterr().out
    assert crear_admin.main(["--email", "nadie@example.com"]) == 1


# ------------------------------------------------------------------ ventana de gracia
def test_refresh_viejo_dentro_de_la_gracia_no_cierra_la_sesion(flujo, clock):
    flujo.sesion()
    viejo = flujo.client.cookies.get("fluxus_refresh")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 200
    nuevo = flujo.client.cookies.get("fluxus_refresh")
    clock.advance(seconds=19)
    # Una recarga cortó la respuesta y el navegador mandó otra vez el viejo.
    flujo.client.cookies.set("fluxus_refresh", viejo, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 200
    # La sesión sigue viva: el token "nuevo" de la primera rotación también sirve.
    flujo.client.cookies.set("fluxus_refresh", nuevo, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 200
    with Session(get_engine()) as s:
        assert s.scalar(select(Auditoria).where(Auditoria.accion == "REFRESH_GRACIA"))


def test_refresh_viejo_fuera_de_la_gracia_es_reuso(flujo, clock):
    flujo.sesion()
    viejo = flujo.client.cookies.get("fluxus_refresh")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 200
    nuevo = flujo.client.cookies.get("fluxus_refresh")
    clock.advance(seconds=21)
    flujo.client.cookies.set("fluxus_refresh", viejo, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401
    flujo.client.cookies.set("fluxus_refresh", nuevo, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_token_del_logout_no_tiene_gracia(flujo):
    flujo.sesion()
    cookie = flujo.client.cookies.get("fluxus_refresh")
    assert flujo.client.post("/api/auth/logout", headers=CSRF).status_code in (200, 204)
    flujo.client.cookies.set("fluxus_refresh", cookie, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


def test_gracia_cero_la_desactiva(flujo, ajustes):
    ajustes(refresh_gracia_segundos=0)
    flujo.sesion()
    viejo = flujo.client.cookies.get("fluxus_refresh")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 200
    flujo.client.cookies.set("fluxus_refresh", viejo, path="/api/auth")
    assert flujo.client.post("/api/auth/refresh", headers=CSRF).status_code == 401


# ------------------------------------------------------------------ siembra de carga
def test_seed_carga_no_corre_fuera_del_entorno_de_carga(monkeypatch, capsys):
    from app.scripts import seed_carga

    monkeypatch.setenv("CARGA_PASSWORD", PASSWORD)
    assert seed_carga.main(["--usuarios", "1"]) == 1  # APP_ENV=test
    assert "APP_ENV=carga" in capsys.readouterr().err


def test_seed_carga_crea_usuarios_sinteticos(monkeypatch, ajustes, flujo):
    from app.scripts import seed_carga

    ajustes(app_env="carga")
    monkeypatch.setenv("CARGA_PASSWORD", PASSWORD)
    assert seed_carga.main(["--usuarios", "2"]) == 0
    assert seed_carga.main(["--usuarios", "2"]) == 0  # se puede repetir
    with Session(get_engine()) as s:
        emails = s.scalars(select(Usuario.email).where(Usuario.email.like("carga-%"))).all()
    assert sorted(emails) == ["carga-001@example.com", "carga-002@example.com"]
    r = flujo.login("carga-001@example.com", PASSWORD)  # ya activo, con contraseña válida
    assert r.status_code == 200, r.text
