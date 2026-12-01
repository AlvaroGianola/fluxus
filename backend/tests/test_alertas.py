"""Fase 5 — CU-06 Avisar quiebre de caja (H0012) y notificaciones (H0013)."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.jobs import worker
from app.ml import proyeccion as P
from app.models import Alerta, ModeloPredictivo, Notificacion
from app.services import alertas
from tests.historia import cargar, mensual


def vigentes(api) -> list[dict]:
    return api.get("/alertas").json()["items"]


def claves(api) -> set[str]:
    with Session(get_engine()) as s:
        return {a.clave for a in s.scalars(select(Alerta).where(Alerta.estado != "RESUELTA"))}


def notificaciones() -> list[Notificacion]:
    with Session(get_engine()) as s:
        return list(s.scalars(select(Notificacion).order_by(Notificacion.fecha_creacion)))


# ------------------------------------------------------------------ CU-06 A2: saldo ≤ 0
def test_saldo_negativo_dispara_alerta_critica_por_ambos_canales(api, mailer):
    caja = api.cuenta()
    r = api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    assert r.status_code == 201  # la alerta nunca bloquea el registro (CU-06)

    body = api.get("/alertas").json()
    assert body["nivel_riesgo"] == "ALTO" and body["no_leidas"] == 1
    [a] = body["items"]
    assert (a["tipo"], a["severidad"], a["estado"]) == ("QUIEBRE_CAJA", "CRITICA", "ACTIVA")
    assert a["mensaje"] == mensajes.ALERTA_CRITICA
    assert a["moneda"] == "ARS"

    # H0013: notificación en la app + correo, con el registro de ambos canales.
    [n] = notificaciones()
    assert n.data["alerta_id"] == a["id"] and n.data["correo"] == "ENVIADO"
    correo = mailer.ultimo("ana@example.com")
    assert "Saldo negativo" in correo.asunto
    assert mensajes.ALERTA_CRITICA in correo.texto and "/alertas" in correo.texto


def test_alerta_vigente_no_se_repite_y_se_resuelve_sola(api, mailer):
    caja = api.cuenta()
    api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    enviados = len(mailer.enviados)

    api.mov("GASTO", caja["id"], 10, descripcion="Kiosco")  # sigue en negativo
    assert len(vigentes(api)) == 1
    assert len(notificaciones()) == 1 and len(mailer.enviados) == enviados

    api.mov("INGRESO", caja["id"], 50000, descripcion="Sueldo")  # vuelve a positivo
    body = api.get("/alertas").json()
    assert body["items"] == [] and body["nivel_riesgo"] == "BAJO"
    [resuelta] = api.get("/alertas", params={"estado": "RESUELTA"}).json()["items"]
    assert resuelta["fecha_resolucion"] is not None

    # Si vuelve a pasar, es una alerta nueva.
    api.mov("GASTO", caja["id"], 60000, descripcion="Imprevisto")
    assert len(vigentes(api)) == 1 and len(notificaciones()) == 2


# ------------------------------------------------------------------ curso normal: proyectado
def test_quiebre_proyectado_dispara_alerta_alta(api, clock, mailer):
    caja = api.cuenta()
    # Historia sana (+20.000 por mes) pero el alquiler (día 2) llega antes que el sueldo (10).
    cargar(api, caja["id"], mensual(clock, meses=4, dia_sueldo=10, dia_alquiler=2))
    saldo = Decimal(api.saldos(caja["id"])["ARS"])
    api.mov("GASTO", caja["id"], str(saldo - 2000), descripcion="Compra grande")

    # También salta "Gasto alto" (la compra grande es mucho más que el promedio mensual).
    [a] = [x for x in vigentes(api) if x["tipo"] == "QUIEBRE_CAJA"]
    assert a["severidad"] == "ALTA"
    assert "mañana" in a["mensaje"]
    assert a["mensaje"].startswith(mensajes.ALERTA_QUIEBRE)
    assert a["datos"]["fecha_quiebre"] == "2026-12-02" and a["datos"]["dias"] == 1
    assert api.get("/alertas").json()["nivel_riesgo"] == "ALTO"
    assert "Quiebre de caja proyectado" in mailer.ultimo("ana@example.com").asunto


# ------------------------------------------------------------------ A1: tendencia en baja
def test_tendencia_negativa_dispara_advertencia_media_sin_correo(api, clock, mailer):
    caja = api.cuenta(saldo_inicial="1000000")
    # Netos: -10.000, -15.000, +10.000, -20.000 → tendencia negativa sin 3 déficits seguidos.
    cargar(
        api,
        caja["id"],
        mensual(
            clock, meses=4, sueldo=100000, alquiler=40000, variables=[70000, 75000, 50000, 80000]
        ),
    )
    enviados = len(mailer.enviados)
    api.mov("GASTO", caja["id"], 100, descripcion="Kiosco")

    [a] = vigentes(api)
    assert (a["tipo"], a["severidad"]) == ("SALDO_BAJO", "MEDIA")
    assert a["mensaje"].startswith(mensajes.ALERTA_TENDENCIA)
    assert api.get("/alertas").json()["nivel_riesgo"] == "MEDIO"
    assert len(mailer.enviados) == enviados  # MEDIA: solo en la app
    [n] = notificaciones()
    assert n.data["correo"] == "NO_CORRESPONDE"


def test_deficits_recurrentes_disparan_alerta_critica(api, clock):
    caja = api.cuenta(saldo_inicial="1000000")
    cargar(api, caja["id"], mensual(clock, meses=4, sueldo=100000, alquiler=50000, variable=70000))
    api.mov("GASTO", caja["id"], 100, descripcion="Kiosco")
    [a] = vigentes(api)
    assert (a["tipo"], a["severidad"]) == ("QUIEBRE_CAJA", "CRITICA")
    assert a["mensaje"] == mensajes.ALERTA_DEFICIT.format(4)


# ------------------------------------------------------------------ canales (H0013)
def test_sin_correo_si_el_usuario_lo_desactiva(api, mailer):
    r = api.patch("/me", {"alertas_correo": False})
    assert r.status_code == 200 and r.json()["usuario"]["alertas_correo"] is False
    enviados = len(mailer.enviados)
    caja = api.cuenta()
    api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    assert len(vigentes(api)) == 1
    assert len(mailer.enviados) == enviados
    assert notificaciones()[0].data["correo"] == "DESACTIVADO"


def test_smtp_caido_no_impide_la_alerta(api, mailer):
    caja = api.cuenta()
    mailer.fallar = True
    assert api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado").status_code == 201
    assert len(vigentes(api)) == 1
    assert notificaciones()[0].data["correo"] == "FALLIDO"


def test_un_error_del_motor_no_rompe_el_registro(api, monkeypatch):
    def explota(*a, **k):
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(alertas, "evaluar", explota)
    caja = api.cuenta()
    assert api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado").status_code == 201
    assert vigentes(api) == []


def test_moneda_solo_con_tarjeta_no_dispara_alertas(api):
    visa = api.cuenta(alias="Visa", tipo="TARJETA_CREDITO", moneda="USD")
    api.mov("GASTO", visa["id"], 50, descripcion="Suscripción")
    assert vigentes(api) == []


def test_archivar_y_borrar_movimientos_reevalua(api):
    caja = api.cuenta()
    r = api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    assert len(vigentes(api)) == 1
    api.delete(f"/movimientos/{r.json()['movimiento']['id']}")
    assert vigentes(api) == []


# ------------------------------------------------------------------ lectura
def test_marcar_leidas_y_notificaciones(api, otro):
    caja = api.cuenta()
    api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    [a] = vigentes(api)
    assert api.get("/notificaciones").json()["no_leidas"] == 1

    assert otro.post(f"/alertas/{a['id']}/leer").status_code == 404  # propiedad
    r = api.post(f"/alertas/{a['id']}/leer")
    assert r.status_code == 200 and r.json()["estado"] == "LEIDA"
    assert r.json()["fecha_lectura"] is not None
    body = api.get("/alertas").json()
    assert body["no_leidas"] == 0 and body["vigentes"] == 1  # sigue vigente
    assert api.get("/notificaciones").json()["no_leidas"] == 0

    assert api.post("/alertas/leer-todas").json()["mensaje"] == mensajes.ALERTAS_LEIDAS.format(0)
    assert otro.get("/alertas").json()["items"] == []
    assert otro.get("/notificaciones").json()["items"] == []


def test_leer_notificaciones(api):
    caja = api.cuenta()
    api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    [n] = api.get("/notificaciones").json()["items"]
    assert api.post(f"/notificaciones/{n['id']}/leer").status_code == 200
    assert api.get("/notificaciones").json()["no_leidas"] == 0
    assert api.post("/notificaciones/leer-todas").status_code == 200


def test_filtros_de_alertas(api):
    caja = api.cuenta()
    api.mov("GASTO", caja["id"], 1000, descripcion="Supermercado")
    assert len(api.get("/alertas", params={"severidad": "CRITICA"}).json()["items"]) == 1
    assert api.get("/alertas", params={"severidad": "MEDIA"}).json()["items"] == []
    assert len(api.get("/alertas", params={"estado": "TODAS"}).json()["items"]) == 1
    assert api.get("/alertas", params={"estado": "OTRO"}).status_code == 422


# ------------------------------------------------------------------ reglas extra (puras)
def test_regla_cobro_duplicado_de_suscripcion():
    hoy = date(2026, 12, 20)
    flujos = []
    for mes in (8, 9, 10, 11):
        flujos.append(P.Flujo(date(2026, mes, 3), Decimal("-5000"), "GASTO", "netflix"))
        flujos.append(P.Flujo(date(2026, mes, 1), Decimal("90000"), "INGRESO", "sueldo"))
    flujos += [
        P.Flujo(date(2026, 12, 3), Decimal("-5000"), "GASTO", "netflix"),
        P.Flujo(date(2026, 12, 4), Decimal("-5000"), "GASTO", "netflix"),
    ]
    p = P.proyectar(flujos, Decimal("100000"), hoy)
    [d] = alertas.reglas_suscripcion(p, flujos, "ARS")
    assert d.tipo.value == "SUSCRIPCION" and d.datos["cobros"] == 2
    assert d.clave == "SUSCRIPCION:ARS:netflix:2026-12"


def test_regla_gasto_alto_por_categoria():
    hoy = date(2026, 12, 20)
    flujos = [
        P.Flujo(date(2026, mes, 1), Decimal("90000"), "INGRESO", "sueldo") for mes in (8, 9, 10, 11)
    ] + [
        P.Flujo(date(2026, mes, 9), Decimal("-40000"), "GASTO", f"x{mes}") for mes in (8, 9, 10, 11)
    ]
    p = P.proyectar(flujos, Decimal("100000"), hoy)
    gastos = {
        "Salud": {"2026-09": 5000, "2026-10": 6000, "2026-11": 4000, "2026-12": 30000},
        "Transporte": {"2026-09": 9000, "2026-10": 9000, "2026-11": 9000, "2026-12": 10000},
    }
    [d] = alertas.reglas_gasto_alto(gastos, p, "ARS")
    assert d.datos["categoria"] == "Salud" and d.severidad.value == "BAJA"


def test_nivel_de_riesgo():
    def a(sev: str, estado: str = "ACTIVA") -> Alerta:
        return Alerta(severidad=sev, estado=estado)

    assert alertas.nivel_riesgo([]) == "BAJO"
    assert alertas.nivel_riesgo([a("BAJA"), a("INFO")]) == "BAJO"
    assert alertas.nivel_riesgo([a("MEDIA")]) == "MEDIO"
    assert alertas.nivel_riesgo([a("MEDIA"), a("ALTA", "LEIDA")]) == "ALTO"
    assert alertas.nivel_riesgo([a("CRITICA", "RESUELTA")]) == "BAJO"


# ------------------------------------------------------------------ job nocturno
def test_job_nocturno_evalua_a_todos_los_usuarios(api, otro, clock, mailer, monkeypatch):
    caja = api.cuenta()
    cargar(api, caja["id"], [("GASTO", Decimal("500"), clock.now(), "Compra")])
    assert vigentes(api) == []  # se cargó sin pasar por la API: todavía no se evaluó

    monkeypatch.setattr(worker, "get_clock", lambda: clock)
    monkeypatch.setattr(worker, "get_mailer", lambda: mailer)
    total = worker.proyeccion_nocturna()
    assert total["usuarios"] == 2 and total["alertas_nuevas"] == 1 and total["errores"] == 0
    assert len(vigentes(api)) == 1
    assert claves(api) == {"QUIEBRE_CAJA:SALDO:ARS"}


def test_metricas_del_modelo_quedan_registradas(api, clock, monkeypatch):
    caja = api.cuenta()
    cargar(api, caja["id"], mensual(clock, meses=4))
    monkeypatch.setattr(worker, "get_clock", lambda: clock)
    m = worker.metricas_modelo(n_usuarios=5)
    assert m["usuarios"]["series_evaluadas"] == 1
    with Session(get_engine()) as s:
        registro = s.scalars(select(ModeloPredictivo)).one()
        assert registro.metricas["sintetico"]["usuarios"] == 5
        assert registro.metricas["usuarios"]["mae_promedio"] is not None
