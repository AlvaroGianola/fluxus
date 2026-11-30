"""CU-11 (histórico), CU-10 (balance) e invariante saldo == suma de movimientos."""

import random
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.models import SaldoCuenta
from app.services.saldos import recalcular_desde_movimientos


def _cargar(api):
    caja = api.cuenta("Caja", saldo_inicial=10000)
    visa = api.cuenta("Visa", tipo="TARJETA_CREDITO")
    alim = api.categoria("Alimentación")
    api.mov("INGRESO", caja["id"], 5000, fecha="2026-11-01", confirmar_retroactivo=True)
    api.mov(
        "GASTO", caja["id"], 300, fecha="2026-11-10", confirmar_retroactivo=True, categoria_id=alim
    )
    api.mov("GASTO", visa["id"], 700, fecha="2026-11-20", confirmar_retroactivo=True)
    api.mov("GASTO", visa["id"], 50, fecha="2026-12-01", categoria_id=alim)
    return caja, visa, alim


# ------------------------------------------------------------------ CU-11
def test_historico_completo_orden_descendente(api):
    _cargar(api)
    r = api.get("/movimientos")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 5  # 4 + saldo inicial
    fechas = [m["fecha"] for m in body["items"]]
    assert fechas == sorted(fechas, reverse=True)
    assert body["mensaje"] is None


def test_filtro_por_fechas_inclusivo(api):
    _cargar(api)
    r = api.get("/movimientos", params={"desde": "2026-11-10", "hasta": "2026-11-20"})
    assert [m["monto"] for m in r.json()["items"]] == ["700.00", "300.00"]


def test_filtro_por_tipo(api):
    _cargar(api)
    r = api.get("/movimientos", params={"tipo": "ingreso"})
    assert [m["tipo"] for m in r.json()["items"]] == ["INGRESO"]


def test_filtro_por_cuenta_y_categoria(api):
    _, visa, alim = _cargar(api)
    r = api.get("/movimientos", params={"cuenta_id": visa["id"]})
    assert r.json()["total"] == 2
    r = api.get("/movimientos", params={"categoria_id": alim})
    assert r.json()["total"] == 2
    r = api.get("/movimientos", params={"cuenta_id": visa["id"], "categoria_id": alim})
    assert r.json()["total"] == 1


def test_paginacion(api):
    _cargar(api)
    p1 = api.get("/movimientos", params={"limite": 2}).json()
    p2 = api.get("/movimientos", params={"limite": 2, "desplazamiento": 2}).json()
    assert p1["total"] == p2["total"] == 5
    ids = [m["id"] for m in p1["items"] + p2["items"]]
    assert len(set(ids)) == 4


def test_a1_sin_resultados(api):
    _cargar(api)
    r = api.get("/movimientos", params={"desde": "2020-01-01", "hasta": "2020-01-31"})
    assert r.status_code == 200
    assert r.json()["items"] == []
    assert r.json()["mensaje"] == mensajes.HISTORICO_SIN_RESULTADOS


def test_filtros_invalidos(api):
    assert (
        api.get("/movimientos", params={"desde": "2026-12-01", "hasta": "2026-11-01"}).status_code
        == 422
    )
    assert api.get("/movimientos", params={"tipo": "OTRO"}).status_code == 422
    assert api.get("/movimientos", params={"limite": 1000}).status_code == 422


def test_historico_solo_del_usuario(api, otro):
    _cargar(api)
    assert otro.get("/movimientos").json()["total"] == 0


# ------------------------------------------------------------------ CU-10
def test_balance_por_cuenta_y_por_moneda(api):
    caja, visa, _ = _cargar(api)
    usd = api.cuenta("Dólares", moneda="USD", saldo_inicial=100)
    api.mov("GASTO", visa["id"], "12.99", moneda="USD")

    b = api.get("/balances").json()
    por_cuenta = {
        c["alias"]: {s["moneda"]: s["saldo"] for s in c["saldos"]} for c in b["por_cuenta"]
    }
    assert por_cuenta["Caja"] == {"ARS": "14700.00"}
    assert por_cuenta["Visa"] == {"ARS": "-750.00", "USD": "-12.99"}
    assert por_cuenta["Dólares"] == {"USD": "100.00"}
    # Consolidado por moneda, sin conversión.
    assert {s["moneda"]: s["saldo"] for s in b["por_moneda"]} == {"ARS": "13950.00", "USD": "87.01"}
    assert b["por_cuenta"][0]["cuenta_id"] == caja["id"]  # la principal primero
    assert usd["id"] in [c["cuenta_id"] for c in b["por_cuenta"]]


def test_balance_sin_cuentas_en_cero(api):
    assert api.get("/balances").json() == {"por_moneda": [], "por_cuenta": []}


def test_balance_cuenta_nueva_en_cero(api):
    api.cuenta("Nueva")
    b = api.get("/balances").json()
    assert b["por_moneda"] == [{"moneda": "ARS", "saldo": "0.00"}]


# ------------------------------------------------------------------ invariante
def test_invariante_saldo_igual_a_suma_de_movimientos(api):
    rnd = random.Random(42)
    cuentas = [api.cuenta("A", saldo_inicial=1000)["id"], api.cuenta("B")["id"]]
    vivos: list[str] = []
    for _ in range(60):
        op = rnd.random()
        if op < 0.6 or not vivos:
            r = api.mov(
                rnd.choice(["INGRESO", "GASTO"]),
                rnd.choice(cuentas),
                f"{rnd.randint(1, 50000) / 100:.2f}",
                moneda=rnd.choice(["ARS", "USD"]),
            )
            assert r.status_code == 201, r.text
            vivos.append(r.json()["movimiento"]["id"])
        elif op < 0.85:
            cambio = rnd.choice(
                [
                    {"monto": f"{rnd.randint(1, 50000) / 100:.2f}"},
                    {"tipo": rnd.choice(["INGRESO", "GASTO"])},
                    {"moneda": rnd.choice(["ARS", "USD", "EUR"])},
                    {"cuenta_id": rnd.choice(cuentas)},
                ]
            )
            r = api.patch(f"/movimientos/{rnd.choice(vivos)}", cambio)
            assert r.status_code in (200, 422), r.text  # 422 = A4 sin cambios
        else:
            mov = vivos.pop(rnd.randrange(len(vivos)))
            assert api.delete(f"/movimientos/{mov}").status_code == 200

    with Session(get_engine()) as s:
        for cuenta_id in cuentas:
            esperado = recalcular_desde_movimientos(s, cuenta_id)
            guardado = {
                f.moneda: f.saldo
                for f in s.scalars(select(SaldoCuenta).where(SaldoCuenta.cuenta_id == cuenta_id))
            }
            for moneda in set(esperado) | set(guardado):
                assert guardado.get(moneda, Decimal("0")) == esperado.get(moneda, Decimal("0")), (
                    cuenta_id,
                    moneda,
                )
