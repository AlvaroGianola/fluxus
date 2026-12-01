"""Resumen del dashboard, filtros nuevos del histórico (q, moneda, totales) y CSV."""

from decimal import Decimal

from app.services.exportar import texto_seguro


def _datos(api):
    caja = api.cuenta("Caja", saldo_inicial=10000)  # ajuste del 01/12 (no cuenta como ingreso)
    visa = api.cuenta("Visa", tipo="TARJETA_CREDITO")
    alim = api.categoria("Alimentación")
    transp = api.categoria("Transporte")
    # Mes actual (el reloj de los tests está en 2026-12-01 09:00 AR).
    api.mov("INGRESO", caja["id"], 5000, descripcion="Sueldo")
    api.mov("GASTO", caja["id"], 300, descripcion="Supermercado Día", categoria_id=alim)
    api.mov("GASTO", visa["id"], 100, descripcion="Uber al centro", categoria_id=transp)
    api.mov("GASTO", visa["id"], "12.50", moneda="USD", descripcion="Suscripción")
    # Mes anterior: no entra en los totales del mes.
    api.mov(
        "GASTO",
        caja["id"],
        700,
        fecha="2026-11-20",
        confirmar_retroactivo=True,
        descripcion="Supermercado Coto",
        categoria_id=alim,
    )
    return caja, visa


# ------------------------------------------------------------------ resumen
def test_resumen_del_mes_en_ars(api):
    _datos(api)
    r = api.get("/resumen", params={"moneda": "ARS"})
    assert r.status_code == 200
    b = r.json()
    assert b["saldo_actual"] == "13900.00"  # 10000 + 5000 - 300 - 100 - 700
    assert b["ingresos_mes"] == "5000.00"
    assert b["gastos_mes"] == "400.00"
    assert b["neto_mes"] == "4600.00"
    cats = {c["nombre"]: (c["total"], c["porcentaje"]) for c in b["gastos_por_categoria"]}
    assert cats == {"Alimentación": ("300.00", "75.0"), "Transporte": ("100.00", "25.0")}
    assert b["monedas"] == ["ARS", "USD"]
    assert len(b["recientes"]) == 5


def test_resumen_en_usd_separado(api):
    _datos(api)
    b = api.get("/resumen", params={"moneda": "USD"}).json()
    assert b["saldo_actual"] == "-12.50"
    assert b["gastos_mes"] == "12.50"
    # "Suscripción" sin categoría elegida: CU-05 la categoriza como Servicios.
    assert b["gastos_por_categoria"][0]["nombre"] == "Servicios"


def test_evolucion_del_saldo_30_dias(api, clock):
    caja = api.cuenta("Caja")
    api.mov("INGRESO", caja["id"], 1000, fecha="2026-11-10", confirmar_retroactivo=True)
    api.mov("GASTO", caja["id"], 400, fecha="2026-11-25", confirmar_retroactivo=True)
    evol = api.get("/resumen").json()["evolucion"]
    assert len(evol) == 30
    assert evol[-1] == {"fecha": "2026-12-01", "saldo": "600.00"}
    por_fecha = {p["fecha"]: p["saldo"] for p in evol}
    assert por_fecha["2026-11-09"] == "0.00"
    assert por_fecha["2026-11-10"] == "1000.00"
    assert por_fecha["2026-11-24"] == "1000.00"
    assert por_fecha["2026-11-25"] == "600.00"


def test_resumen_sin_datos(api):
    b = api.get("/resumen").json()
    assert b["saldo_actual"] == "0.00"
    assert b["gastos_por_categoria"] == []
    assert all(p["saldo"] == "0.00" for p in b["evolucion"])


def test_resumen_moneda_invalida(api):
    assert api.get("/resumen", params={"moneda": "BTC"}).status_code == 422


def test_resumen_aislado_por_usuario(api, otro):
    _datos(api)
    assert otro.get("/resumen").json()["saldo_actual"] == "0.00"


# ------------------------------------------------------------------ filtros nuevos
def test_busqueda_por_texto_en_descripcion_y_categoria(api):
    _datos(api)
    r = api.get("/movimientos", params={"q": "supermercado"}).json()
    assert {m["descripcion"] for m in r["items"]} == {"Supermercado Día", "Supermercado Coto"}
    r = api.get("/movimientos", params={"q": "transp"}).json()  # nombre de la categoría
    assert [m["descripcion"] for m in r["items"]] == ["Uber al centro"]


def test_busqueda_escapa_comodines(api):
    _datos(api)
    assert api.get("/movimientos", params={"q": "%"}).json()["total"] == 0
    assert api.get("/movimientos", params={"q": "_"}).json()["total"] == 0


def test_filtro_por_moneda(api):
    _datos(api)
    r = api.get("/movimientos", params={"moneda": "usd"}).json()
    assert [m["moneda"] for m in r["items"]] == ["USD"]
    assert api.get("/movimientos", params={"moneda": "BTC"}).status_code == 422


def test_totales_del_filtro_completo_por_moneda(api):
    _datos(api)
    r = api.get("/movimientos", params={"limite": 1}).json()
    totales = {t["moneda"]: t for t in r["totales"]}
    assert totales["ARS"] == {
        "moneda": "ARS",
        "ingresos": "5000.00",
        "gastos": "1100.00",
        "neto": "3900.00",
    }
    assert totales["USD"]["gastos"] == "12.50"
    assert len(r["items"]) == 1  # los totales no dependen de la página


# ------------------------------------------------------------------ CSV
def test_exportar_csv(api):
    _datos(api)
    r = api.get("/movimientos/exportar", params={"moneda": "ARS"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    texto = r.content.decode("utf-8")
    assert texto.startswith("﻿")
    lineas = texto.lstrip("﻿").strip().split("\r\n")
    assert lineas[0] == "Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto"
    assert len(lineas) == 1 + 5  # ajuste + ingreso + 3 gastos en ARS
    assert any(";Gasto;Supermercado Día;Alimentación;Caja;ARS;-300,00" in x for x in lineas)


def test_exportar_protege_contra_formulas(api):
    caja = api.cuenta("Caja")
    api.mov("INGRESO", caja["id"], 10, descripcion='=HYPERLINK("http://x")')
    texto = api.get("/movimientos/exportar").content.decode("utf-8")
    assert "'=HYPERLINK" in texto  # prefijado con apóstrofo (Excel no lo evalúa)
    assert ";=HYPERLINK" not in texto and ';"=HYPERLINK' not in texto


def test_texto_seguro():
    assert texto_seguro("=1+1") == "'=1+1"
    assert texto_seguro("@SUMA") == "'@SUMA"
    assert texto_seguro("Normal") == "Normal"
    assert texto_seguro(None) == ""


def test_exportar_aislado_por_usuario(api, otro):
    _datos(api)
    texto = otro.get("/movimientos/exportar").content.decode("utf-8")
    assert texto.lstrip("﻿").strip().count("\r\n") == 0  # solo encabezado


def test_exportar_requiere_sesion(client):
    assert client.get("/api/movimientos/exportar").status_code == 401


def test_decimal_suma_exacta():
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
