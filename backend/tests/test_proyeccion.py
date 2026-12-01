"""Fase 5 — CU-09 Proyectar gastos (H0009, H0010, H0011)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.ml import proyeccion as P
from app.ml.evaluar_proyeccion import evaluar
from app.models import ModeloPredictivo, ProyeccionMensual
from tests.historia import cargar, mensual


def D(x) -> Decimal:
    return Decimal(str(x))


def historia_estable(meses: int, hasta: date, *, sueldo=1000, alquiler=400, variable=300):
    """Flujos de `meses` meses cerrados antes de `hasta` (y nada en el mes de `hasta`)."""
    flujos = []
    for k in range(meses, 0, -1):
        m = P._sumar_meses(hasta.replace(day=1), -k)
        flujos.append(P.Flujo(m.replace(day=1), D(sueldo), "INGRESO", "sueldo"))
        flujos.append(P.Flujo(m.replace(day=5), D(-alquiler), "GASTO", "alquiler"))
        for i in range(10):  # variable: 10 compras distintas
            flujos.append(
                P.Flujo(m.replace(day=2 + 2 * i), D(-variable / 10), "GASTO", f"compra {k} {i}")
            )
    return flujos


# ------------------------------------------------------------------ modelo (puro)
def test_sin_historial_la_proyeccion_es_plana_y_parcial():
    p = P.proyectar([], D(5000), date(2026, 12, 10))
    assert p.parcial and p.meses_historial == 0
    assert len(p.meses) == 7  # este mes + 6
    assert {m.saldo_final for m in p.meses} == {D("5000.00")}
    assert p.fecha_quiebre is None


def test_detecta_recurrentes_y_proyecta_el_neto_mensual():
    hoy = date(2026, 12, 15)
    flujos = historia_estable(6, hoy)
    p = P.proyectar(flujos, D(10000), hoy)
    claves = {(r.tipo, r.clave): r for r in p.recurrentes}
    assert ("INGRESO", "sueldo") in claves and ("GASTO", "alquiler") in claves
    assert claves[("INGRESO", "sueldo")].dia == 1
    assert not p.parcial and p.meses_historial == 6
    # Neto mensual: 1000 - 400 - 300 = +300. Entre el cierre de enero y el de febrero:
    delta = p.a_meses(2).saldo_final - p.a_meses(1).saldo_final
    assert abs(delta - 300) < 5
    # En lo que queda de diciembre no hay sueldo ni alquiler (ya pasaron sus días... no:
    # no ocurrieron este mes, así que se esperan): se suman los dos y medio mes variable.
    esperado = 10000 + 1000 - 400 - 300 * (31 - 15) / 31
    assert abs(float(p.cierre_mes.saldo_final) - esperado) < 5
    assert p.serie[0].fecha == hoy + timedelta(days=1)
    assert p.confianza >= D("0.80")


def test_compromiso_ya_cobrado_este_mes_no_se_vuelve_a_proyectar():
    hoy = date(2026, 12, 15)
    flujos = historia_estable(4, hoy) + [
        P.Flujo(date(2026, 12, 1), D(1000), "INGRESO", "sueldo"),
        P.Flujo(date(2026, 12, 5), D(-400), "GASTO", "alquiler"),
    ]
    p = P.proyectar(flujos, D(10000), hoy)
    esperado = 10000 - 300 * (31 - 15) / 31
    assert abs(float(p.cierre_mes.saldo_final) - esperado) < 5


def test_banda_se_ensancha_con_el_horizonte():
    hoy = date(2026, 12, 15)
    flujos = historia_estable(6, hoy)
    flujos.append(P.Flujo(date(2026, 9, 20), D(-250), "GASTO", "algo raro"))  # ruido
    p = P.proyectar(flujos, D(10000), hoy)
    ancho = [m.superior - m.inferior for m in p.meses]
    assert ancho == sorted(ancho) and ancho[-1] > ancho[0]


def test_con_menos_de_tres_meses_la_proyeccion_es_parcial():
    hoy = date(2026, 12, 15)
    p = P.proyectar(historia_estable(2, hoy), D(10000), hoy)
    assert p.parcial and p.meses_historial == 2
    assert p.confianza <= D("0.50")


def test_primer_mes_incompleto_no_cuenta():
    flujos = [P.Flujo(date(2026, 10, 20), D(-10), "GASTO", "x")]  # arranca el 20/10
    assert P.meses_completos(flujos, date(2026, 12, 3)) == ["2026-11"]
    flujos = [P.Flujo(date(2026, 10, 2), D(-10), "GASTO", "x")]
    assert P.meses_completos(flujos, date(2026, 12, 3)) == ["2026-10", "2026-11"]
    # Hoy es el último día del mes: ese mes ya está cerrado.
    assert P.meses_completos(flujos, date(2026, 11, 30)) == ["2026-10", "2026-11"]


def test_un_mes_atipico_no_tuerce_la_proyeccion():
    hoy = date(2026, 12, 15)
    base = historia_estable(6, hoy)
    con_imprevisto = base + [P.Flujo(date(2026, 10, 12), D(-3000), "GASTO", "imprevisto")]
    a = P.proyectar(base, D(10000), hoy)
    b = P.proyectar(con_imprevisto, D(10000), hoy)
    assert abs(b.neto_variable_mensual - a.neto_variable_mensual) < 200


def test_quiebre_y_deficits_consecutivos():
    hoy = date(2026, 12, 15)
    flujos = historia_estable(4, hoy, sueldo=1000, alquiler=500, variable=700)  # -200/mes
    p = P.proyectar(flujos, D(300), hoy)
    assert p.deficits_consecutivos == 4
    assert p.fecha_quiebre is not None and p.fecha_quiebre > hoy
    assert P.proyectar(flujos, D(-5), hoy).fecha_quiebre == hoy


def test_los_ajustes_mueven_el_saldo_pero_no_son_flujo():
    hoy = date(2026, 12, 15)
    flujos = historia_estable(4, hoy)
    con_ajuste = flujos + [P.Flujo(date(2026, 10, 3), D(50000), "AJUSTE", "saldo inicial")]
    assert (
        P.proyectar(flujos, D(1000), hoy).neto_variable_mensual
        == P.proyectar(con_ajuste, D(1000), hoy).neto_variable_mensual
    )


def test_hoy_ultimo_dia_del_mes():
    hoy = date(2026, 11, 30)
    p = P.proyectar(historia_estable(4, date(2026, 12, 1)), D(1000), hoy)
    assert p.cierre_mes.mes == "2026-11" and p.cierre_mes.saldo_final == D("1000.00")
    assert p.a_meses(1).mes == "2026-12"


# ------------------------------------------------------------------ validación (H0011)
def test_validar_compara_proyeccion_con_saldo_real():
    hoy = date(2026, 12, 15)
    flujos = historia_estable(6, hoy)
    saldo = D(10000)
    v = P.validar(flujos, saldo, hoy)
    assert len(v.detalle) == 5  # el primer mes no tiene historia previa
    assert v.mae is not None and v.mae < 50  # historia sin ruido: error casi nulo
    assert v.mape is not None and v.mape < 1
    assert P.saldo_al(flujos, saldo, date(2026, 11, 30)) == saldo


def test_h0011_mape_sintetico_no_supera_15_por_ciento():
    m = evaluar(n_usuarios=25)
    assert m["mape"] <= 15, m
    assert m["wape"] <= 15, m
    assert m["mape_por_historial"]["3+ meses"] <= 15


# ------------------------------------------------------------------ API (H0010)
def test_proyeccion_sin_movimientos_muestra_aviso_de_cu08(api):
    r = api.get("/proyeccion")
    assert r.status_code == 200
    body = r.json()
    assert body["sin_datos"] is True
    assert body["mensaje"] == mensajes.SALUD_SIN_DATOS
    assert body["aviso"] == mensajes.PROYECCION_AVISO


def test_proyeccion_con_historia_se_guarda_y_registra_el_modelo(api, clock):
    caja = api.cuenta()
    cargar(api, caja["id"], mensual(clock, meses=4, sueldo=100000, alquiler=40000, variable=30000))
    r = api.get("/proyeccion")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["parcial"] is False and body["meses_historial"] == 4
    assert body["mensaje"] is None
    assert len(body["meses"]) == 7 and body["cierre_mes"]["mes"] == "2026-12"
    assert len(body["serie"]) == 62
    assert {x["descripcion"] for x in body["recurrentes"]} >= {"sueldo", "alquiler"}
    assert body["modelo"] == f"{P.NOMBRE}-{P.VERSION}"
    with Session(get_engine()) as s:
        filas = s.scalars(select(ProyeccionMensual).order_by(ProyeccionMensual.mes)).all()
        assert [f.mes for f in filas][:2] == ["2026-12", "2027-01"]
        assert all(f.moneda == "ARS" and not f.parcial for f in filas)
        modelo = s.scalars(select(ModeloPredictivo)).one()
        assert modelo.tipo_modelo == "REGRESION_LINEAL" and modelo.version == P.VERSION
    # Recalcular reemplaza (no duplica) las filas.
    api.get("/proyeccion")
    with Session(get_engine()) as s:
        assert len(s.scalars(select(ProyeccionMensual)).all()) == 7


def test_proyeccion_parcial_con_poco_historial(api, clock):
    caja = api.cuenta()
    cargar(api, caja["id"], mensual(clock, meses=1))
    body = api.get("/proyeccion").json()
    assert body["parcial"] is True
    assert body["mensaje"] == mensajes.PROYECCION_PARCIAL


def test_proyeccion_moneda_invalida(api):
    assert api.get("/proyeccion", params={"moneda": "BTC"}).status_code == 422


def test_precision_del_usuario(api, clock):
    caja = api.cuenta()
    assert api.get("/proyeccion/precision").json()["mensaje"] == mensajes.PRECISION_SIN_DATOS
    cargar(api, caja["id"], mensual(clock, meses=5))
    body = api.get("/proyeccion/precision").json()
    assert body["meses_evaluados"] == 4
    assert body["mae"] is not None and body["mensaje"] is None
    assert {"mes", "proyectado", "real", "error"} <= set(body["detalle"][0])


def test_proyeccion_es_por_usuario(api, otro, clock):
    caja = api.cuenta()
    cargar(api, caja["id"], mensual(clock, meses=4))
    assert otro.get("/proyeccion").json()["sin_datos"] is True


@pytest.mark.parametrize("ruta", ["/proyeccion", "/proyeccion/precision", "/alertas"])
def test_requiere_sesion(client, ruta):
    assert client.get(f"/api{ruta}").status_code == 401
