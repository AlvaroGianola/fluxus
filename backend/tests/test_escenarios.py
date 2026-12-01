"""Fase 6 — CU-07 Simular gasto futuro (H0014) y comparar escenarios (H0015)."""

import time
import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.ml import escenarios as E
from app.ml import proyeccion as P
from app.models import (
    Alerta,
    Auditoria,
    Categoria,
    EscenarioMovimiento,
    EscenarioSimulacion,
    Movimiento,
    Notificacion,
    SaldoCuenta,
)
from tests.historia import cargar, mensual


def D(x) -> Decimal:
    return Decimal(str(x))


HOY = date(2026, 12, 15)


def historia(meses: int = 6, *, sueldo=1000, alquiler=400, variable=300) -> list[P.Flujo]:
    flujos = []
    for k in range(meses, 0, -1):
        m = P._sumar_meses(HOY.replace(day=1), -k)
        flujos.append(P.Flujo(m.replace(day=1), D(sueldo), "INGRESO", "sueldo"))
        flujos.append(P.Flujo(m.replace(day=5), D(-alquiler), "GASTO", "alquiler"))
        for i in range(10):
            flujos.append(
                P.Flujo(m.replace(day=2 + 2 * i), D(-variable / 10), "GASTO", f"compra {k} {i}")
            )
    return flujos


def base(saldo=10000, **kw) -> P.Proyeccion:
    return P.proyectar(historia(**kw), D(saldo), HOY)


def gasto(fecha: date, monto, **kw) -> E.MovimientoSimulado:
    return E.MovimientoSimulado(fecha, D(monto), E.EGRESO, **kw)


# ------------------------------------------------------------------ motor (puro)
def test_el_escenario_no_modifica_la_proyeccion_base():
    b = base()
    antes = [(x.fecha, x.saldo) for x in b.serie]
    meses_antes = [m.saldo_final for m in b.meses]
    r = E.aplicar(b, [gasto(date(2027, 1, 10), 2000)])
    assert [(x.fecha, x.saldo) for x in b.serie] == antes
    assert [m.saldo_final for m in b.meses] == meses_antes
    assert r.serie is not b.serie and r.serie_base is b.serie


def test_variacion_exacta_desde_la_fecha_del_gasto():
    b = base()
    r = E.aplicar(b, [gasto(date(2027, 1, 10), 2000, descripcion="Notebook")])
    assert r.mes_referencia == "2027-01"
    assert r.variacion == D(-2000) and r.total == D(-2000)
    assert r.variacion_pct == (D(-2000) / abs(r.saldo_base_referencia) * 100).quantize(D("0.01"))
    por_fecha = {x.fecha: x for x in r.serie}
    base_fecha = {x.fecha: x for x in b.serie}
    assert por_fecha[date(2027, 1, 9)].saldo == base_fecha[date(2027, 1, 9)].saldo
    assert por_fecha[date(2027, 1, 10)].saldo == base_fecha[date(2027, 1, 10)].saldo - 2000
    dif = {m.mes: m.diferencia for m in r.meses}
    assert dif["2026-12"] == 0 and dif["2027-01"] == D(-2000) and dif["2027-06"] == D(-2000)
    assert {m.mes: m.movimientos for m in r.meses}["2027-01"] == D(-2000)
    assert r.metricas.saldo_minimo <= r.base.saldo_minimo


def test_gasto_que_deja_el_saldo_en_cero_es_riesgo_alto():
    b = base(saldo=3000)
    r = E.aplicar(b, [gasto(date(2026, 12, 20), 50000)])
    assert r.metricas.riesgo == E.RIESGO_ALTO
    assert r.metricas.fecha_quiebre == date(2026, 12, 20)
    assert "20/12/2026" in r.mensaje_riesgo
    assert r.base.riesgo == E.RIESGO_BAJO  # la base estaba bien


def test_gasto_que_baja_del_colchon_es_riesgo_medio():
    b = base(saldo=10000)
    # Colchón: ¼ del gasto mensual (700) = 175. Un gasto que deja el mínimo entre 0 y 175.
    minimo = min(x.saldo for x in b.serie)
    r = E.aplicar(b, [gasto(date(2026, 12, 16), minimo - 100)])
    assert 0 < r.metricas.saldo_minimo < 175
    assert r.metricas.riesgo == E.RIESGO_MEDIO
    assert r.mensaje_riesgo.startswith("Atención")


def test_compra_segura_usa_el_mensaje_del_prototipo():
    r = E.aplicar(base(), [gasto(date(2027, 2, 1), 100)])
    assert r.metricas.riesgo == E.RIESGO_BAJO
    assert r.mensaje_riesgo == "Esta compra es segura. Tu flujo de caja permanecerá saludable."


def test_un_ingreso_sube_el_saldo_minimo():
    b = base()
    r = E.aplicar(b, [E.MovimientoSimulado(date(2026, 12, 16), D(5000), E.INGRESO)])
    assert r.metricas.saldo_minimo > r.base.saldo_minimo or r.base.saldo_minimo == b.saldo_actual
    assert r.variacion == D(5000)
    assert r.mensaje_riesgo.startswith("Este escenario es seguro")


def test_movimientos_fuera_del_horizonte_no_se_consideran():
    b = base()
    fin = E.fin_horizonte(b)
    assert fin == date(2027, 6, 30)
    r = E.aplicar(b, [gasto(HOY, 100), gasto(date(2027, 7, 1), 100), gasto(fin, 100)])
    assert r.considerados == 1 and r.fuera_de_horizonte == 2
    assert r.total == D(-100) and r.avisos


def test_modificar_un_recurrente_cambia_el_neto_mensual():
    b = base()
    # Sube el alquiler 500 por mes, todos los meses del horizonte.
    movs = [
        gasto(date(y, m, 5), 500, es_modificacion=True)
        for y, m in [(2027, 1), (2027, 2), (2027, 3), (2027, 4), (2027, 5), (2027, 6)]
    ]
    r = E.aplicar(b, movs)
    assert r.proyeccion.neto_recurrente_mensual == b.neto_recurrente_mensual - 500
    # Neto base: 1000 - 400 - 300 = +300; con el aumento pasa a -200 por mes: riesgo medio.
    assert r.metricas.riesgo == E.RIESGO_MEDIO


def test_un_cambio_de_recurrente_no_se_presenta_como_compra():
    r = E.aplicar(base(), [gasto(date(2027, 1, 5), 50, es_modificacion=True)])
    assert r.metricas.riesgo == E.RIESGO_BAJO
    assert r.mensaje_riesgo.startswith("Este escenario es seguro")


def test_sin_historial_se_basa_en_el_saldo_actual():
    b = P.proyectar([], D(5000), HOY)
    r = E.aplicar(b, [gasto(date(2027, 1, 1), 1000)])
    assert r.parcial
    assert r.metricas.saldo_final == D(4000)
    assert r.metricas.riesgo == E.RIESGO_BAJO


def test_recomienda_el_mayor_saldo_minimo_y_desempata_por_saldo_final():
    b = base()
    chico = E.aplicar(b, [gasto(date(2027, 1, 10), 100)])
    grande = E.aplicar(b, [gasto(date(2027, 1, 10), 3000)])
    ingreso = E.aplicar(b, [E.MovimientoSimulado(date(2027, 1, 10), D(500), E.INGRESO)])
    assert E.recomendar([("chico", chico), ("grande", grande)]) == "chico"
    # Un ingreso tarde no cambia el mínimo (que es hoy) pero sí el saldo final.
    assert chico.base.saldo_minimo == b.saldo_actual
    assert E.recomendar([("chico", chico), ("ingreso", ingreso)]) == "ingreso"
    assert E.recomendar([]) is None


# ------------------------------------------------------------------ API
def contar(modelo) -> int:
    with Session(get_engine()) as s:
        return s.scalar(select(func.count()).select_from(modelo))


@pytest.fixture
def con_historia(api, clock):
    caja = api.cuenta()
    cargar(api, caja["id"], mensual(clock, meses=4, sueldo=100000, alquiler=40000, variable=30000))
    return caja


def simulacion(**kw) -> dict:
    return {"nombre": "Notebook", "monto": "50000", "moneda": "ARS", "fecha": "2027-01-15", **kw}


def test_h0014_simular_no_modifica_los_datos_reales(api, con_historia):
    saldos = api.saldos(con_historia["id"])
    movimientos, alertas = contar(Movimiento), contar(Alerta)
    r = api.post("/simulaciones", simulacion(monto="900000"))  # lo deja en negativo
    assert r.status_code == 201, r.text
    body = r.json()
    res = body["resultado"]
    assert res["variacion"] == "-900000.00" and res["mes_referencia"] == "2027-01"
    assert res["riesgo"] == "ALTO" and res["escenario"]["fecha_quiebre"] is not None
    assert res["aviso"] == mensajes.SIMULACION_AVISO
    assert len(res["serie"]) > 180 and {"base", "escenario"} <= set(res["serie"][0])
    assert body["escenario"]["estado"] == "EJECUTADO"
    assert body["escenario"]["resultado"]["riesgo"] == "ALTO"
    # Nada real cambió: ni movimientos, ni saldos, ni alertas o notificaciones.
    assert contar(Movimiento) == movimientos
    assert api.saldos(con_historia["id"]) == saldos
    assert contar(Alerta) == alertas and contar(Notificacion) == 0
    assert contar(EscenarioSimulacion) == 1 and contar(EscenarioMovimiento) == 1


@pytest.mark.parametrize(
    "cambio",
    [
        {"fecha": "2026-12-01"},  # hoy: debe ser posterior
        {"fecha": "2026-11-20"},
        {"fecha": "2027-07-01"},  # fuera del horizonte de 6 meses
        {"monto": "0"},
        {"monto": "-10"},
        {"monto": "12.345"},
        {"cuotas": 0},
        {"cuotas": 25},
        {"tipo": "OTRO"},
    ],
)
def test_cu07_a1_datos_invalidos(api, con_historia, cambio):
    r = api.post("/simulaciones", simulacion(**cambio))
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.SIMULACION_DATOS_INVALIDOS
    assert contar(EscenarioSimulacion) == 0


def test_categoria_ajena_es_invalida(api, otro, con_historia):
    with Session(get_engine()) as s:
        ajena = Categoria(nombre="Secreta", usuario_id=uuid.UUID(otro.get("/me").json()["id"]))
        s.add(ajena)
        s.commit()
        ajena_id = str(ajena.id)
    r = api.post("/simulaciones", simulacion(categoria_id=ajena_id))
    assert r.status_code == 422
    ok = api.post("/simulaciones", simulacion(categoria_id=api.categoria("Salud")))
    assert ok.status_code == 201, ok.text


def test_sin_cuenta_en_la_moneda(api, con_historia):
    r = api.post("/simulaciones", simulacion(moneda="USD"))
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.SIMULACION_SIN_CUENTAS.format("USD")


def test_cu07_a2_error_de_procesamiento(api, con_historia, monkeypatch):
    def falla(*_a, **_k):
        raise RuntimeError("boom")

    monkeypatch.setattr(E, "aplicar", falla)
    r = api.post("/simulaciones", simulacion())
    assert r.status_code == 503
    assert r.json()["mensaje"] == mensajes.SIMULACION_ERROR
    assert contar(EscenarioSimulacion) == 0


def test_cuotas_se_reparten_mes_a_mes(api, con_historia):
    r = api.post("/simulaciones", simulacion(monto="1000", cuotas=3, fecha="2027-01-31"))
    assert r.status_code == 201, r.text
    movs = r.json()["escenario"]["movimientos"]
    assert [m["fecha"] for m in movs] == ["2027-01-31", "2027-02-28", "2027-03-31"]
    assert [m["monto"] for m in movs] == ["333.33", "333.33", "333.34"]
    assert movs[0]["descripcion"] == "Notebook (1/3)"
    assert r.json()["resultado"]["total"] == "-1000.00"


def test_cuotas_que_exceden_el_horizonte_se_avisan(api, con_historia):
    r = api.post("/simulaciones", simulacion(monto="12000", cuotas=12, fecha="2027-01-10"))
    res = r.json()["resultado"]
    assert len(r.json()["escenario"]["movimientos"]) == 12
    assert res["considerados"] == 6 and res["fuera_de_horizonte"] == 6
    assert res["avisos"] and res["total"] == "-6000.00"


def test_escenario_completo_y_chequeo_de_propiedad(api, otro, con_historia):
    r = api.post(
        "/escenarios",
        {
            "nombre": "Mudanza",
            "descripcion": "Alquiler más caro y flete",
            "moneda": "ARS",
            "movimientos": [{"fecha": "2027-02-01", "monto": "80000", "descripcion": "Flete"}],
            "modificaciones": [{"recurrente": "alquiler", "nuevo_monto": "55000"}],
        },
    )
    assert r.status_code == 201, r.text
    esc = r.json()
    assert esc["estado"] == "BORRADOR" and esc["resultado"] is None
    mods = [m for m in esc["movimientos"] if m["es_modificacion"]]
    assert mods and all(m["monto"] == "15000.00" and m["tipo"] == "EGRESO" for m in mods)
    assert mods[0]["fecha"] == "2026-12-05"  # el alquiler de este mes todavía no se cobró
    eid = esc["id"]

    detalle = api.get(f"/escenarios/{eid}")
    assert detalle.status_code == 200
    assert detalle.json()["calculo"]["total"] == str(D(-80000) - 15000 * len(mods)) + ".00"

    assert otro.get(f"/escenarios/{eid}").status_code == 404
    assert otro.post(f"/escenarios/{eid}/ejecutar").status_code == 404
    assert otro.delete(f"/escenarios/{eid}").status_code == 404

    ej = api.post(f"/escenarios/{eid}/ejecutar")
    assert ej.status_code == 200 and ej.json()["estado"] == "EJECUTADO"
    assert ej.json()["resultado"]["riesgo"] in ("ALTO", "MEDIO", "BAJO")

    # Cambiar los movimientos vuelve a BORRADOR.
    p = api.patch(
        f"/escenarios/{eid}",
        {
            "nombre": "Mudanza 2",
            "movimientos": [{"fecha": "2027-03-01", "monto": "1000"}],
            "modificaciones": [],
        },
    )
    assert p.status_code == 200, p.text
    assert p.json()["nombre"] == "Mudanza 2" and p.json()["estado"] == "BORRADOR"
    assert len(p.json()["movimientos"]) == 1

    assert api.post(f"/escenarios/{eid}/archivar").json()["estado"] == "ARCHIVADO"
    assert api.get("/escenarios").json()["items"] == []
    assert len(api.get("/escenarios", params={"estado": "ARCHIVADO"}).json()["items"]) == 1

    assert api.delete(f"/escenarios/{eid}").json()["mensaje"] == mensajes.ESCENARIO_ELIMINADO
    assert api.get(f"/escenarios/{eid}").status_code == 404
    assert api.get("/escenarios", params={"estado": "TODOS"}).json()["items"] == []

    with Session(get_engine()) as s:
        acciones = [a.accion for a in s.scalars(select(Auditoria).order_by(Auditoria.fecha))]
        detalles = [a.detalle for a in s.scalars(select(Auditoria))]
    assert {"ESCENARIO_CREADO", "SIMULACION_EJECUTADA", "ESCENARIO_MODIFICADO"} <= set(acciones)
    assert {"ESCENARIO_ARCHIVADO", "ESCENARIO_ELIMINADO"} <= set(acciones)
    assert not any(d and ("monto" in d or "nombre" in d) for d in detalles)


def test_recurrente_inexistente(api, con_historia):
    r = api.post(
        "/escenarios",
        {"nombre": "X", "modificaciones": [{"recurrente": "netflix", "nuevo_monto": "0"}]},
    )
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.ESCENARIO_RECURRENTE_INEXISTENTE


def test_escenario_vacio_es_invalido(api, con_historia):
    r = api.post("/escenarios", {"nombre": "Vacío"})
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.SIMULACION_DATOS_INVALIDOS


def test_h0015_compara_contra_la_base_y_recomienda(api, con_historia):
    vacia = api.get("/escenarios/comparacion").json()
    assert vacia["mensaje"] == mensajes.COMPARACION_VACIA and vacia["recomendado_id"] is None
    ids = {}
    for nombre, monto, tipo in [
        ("Heladera", "300000", "EGRESO"),
        ("Auriculares", "20000", "EGRESO"),
        ("Venta bici", "50000", "INGRESO"),
    ]:
        r = api.post("/simulaciones", simulacion(nombre=nombre, monto=monto, tipo=tipo))
        ids[nombre] = r.json()["escenario"]["id"]

    body = api.get("/escenarios/comparacion").json()
    assert len(body["escenarios"]) == 3
    assert body["recomendado_id"] == ids["Venta bici"]
    assert "Venta bici" in body["mensaje"]
    por_nombre = {e["nombre"]: e for e in body["escenarios"]}
    assert por_nombre["Venta bici"]["recomendado"] is True
    assert D(por_nombre["Heladera"]["diferencia_final"]) == D(-300000)
    assert len(body["base_meses"]) == 7 and len(por_nombre["Heladera"]["meses"]) == 7

    # Solo dos egresos: gana el más chico.
    sub = api.get(
        "/escenarios/comparacion", params={"ids": [ids["Heladera"], ids["Auriculares"]]}
    ).json()
    assert sub["recomendado_id"] == ids["Auriculares"]


def test_comparar_monedas_distintas(api, con_historia):
    api.cuenta(alias="Dólares", moneda="USD")
    ars = api.post("/simulaciones", simulacion()).json()["escenario"]["id"]
    usd = api.post("/simulaciones", simulacion(moneda="USD", monto="10")).json()["escenario"]["id"]
    r = api.get("/escenarios/comparacion", params={"ids": [ars, usd]})
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.COMPARACION_MONEDAS


def test_comparar_escenario_ajeno_da_404(api, otro, con_historia):
    eid = api.post("/simulaciones", simulacion()).json()["escenario"]["id"]
    otro.cuenta()
    assert otro.get("/escenarios/comparacion", params={"ids": [eid]}).status_code == 404


def test_rendimiento_menos_de_3_segundos(api, clock):
    """CU-07 RNF: la simulación se procesa en menos de 3 segundos (12 meses de historia)."""
    caja = api.cuenta()
    cargar(api, caja["id"], mensual(clock, meses=12, compras=7))
    t0 = time.perf_counter()
    r = api.post("/simulaciones", simulacion())
    assert r.status_code == 201
    assert time.perf_counter() - t0 < 3
    for i in range(9):
        api.post("/simulaciones", simulacion(nombre=f"Gasto {i}", monto=str(1000 * (i + 1))))
    t0 = time.perf_counter()
    assert len(api.get("/escenarios/comparacion").json()["escenarios"]) == 10
    assert time.perf_counter() - t0 < 3


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [("get", "/escenarios"), ("post", "/simulaciones"), ("get", "/escenarios/comparacion")],
)
def test_requiere_sesion(client, metodo, ruta):
    assert getattr(client, metodo)(f"/api{ruta}").status_code == 401


def test_no_toca_saldo_cuenta(api, con_historia):
    with Session(get_engine()) as s:
        antes = [(x.cuenta_id, x.saldo) for x in s.scalars(select(SaldoCuenta))]
    api.post("/simulaciones", simulacion())
    with Session(get_engine()) as s:
        assert [(x.cuenta_id, x.saldo) for x in s.scalars(select(SaldoCuenta))] == antes
