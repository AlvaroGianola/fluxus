"""Gestión de cuentas (agregada) y categorías."""

from app.core import mensajes


def test_crear_primera_cuenta_queda_principal(api):
    c = api.cuenta("Caja de ahorro")
    assert c["es_principal"] is True
    assert c["saldos"] == [{"moneda": "ARS", "saldo": "0.00"}]


def test_una_sola_cuenta_principal(api):
    a = api.cuenta("A")
    b = api.cuenta("B", es_principal=True)
    cuentas = {c["id"]: c for c in api.get("/cuentas").json()}
    assert cuentas[b["id"]]["es_principal"] is True
    assert cuentas[a["id"]]["es_principal"] is False

    r = api.patch(f"/cuentas/{a['id']}", {"es_principal": True})
    assert r.status_code == 200
    principales = [c for c in api.get("/cuentas").json() if c["es_principal"]]
    assert [c["id"] for c in principales] == [a["id"]]


def test_saldo_inicial_genera_ajuste(api):
    c = api.cuenta("Caja", saldo_inicial="1500.50")
    assert api.saldos(c["id"]) == {"ARS": "1500.50"}
    r = api.get("/movimientos")
    assert r.json()["items"][0]["tipo"] == "AJUSTE"


def test_saldo_inicial_negativo_permitido(api):
    c = api.cuenta("Visa", tipo="TARJETA_CREDITO", saldo_inicial=-2000)
    assert api.saldos(c["id"]) == {"ARS": "-2000.00"}


def test_datos_invalidos(api):
    for datos in (
        {"alias": "", "tipo": "CAJA_AHORRO", "moneda": "ARS"},
        {"alias": "X", "tipo": "INVENTADA", "moneda": "ARS"},
        {"alias": "X", "tipo": "CAJA_AHORRO", "moneda": "BTC"},
        {"alias": "X"},
    ):
        r = api.post("/cuentas", datos)
        assert r.status_code == 422, datos
        assert r.json()["mensaje"] == mensajes.CUENTA_DATOS_INVALIDOS


def test_renombrar(api):
    c = api.cuenta("Vieja")
    r = api.patch(f"/cuentas/{c['id']}", {"alias": "Nueva"})
    assert r.json()["cuenta"]["alias"] == "Nueva"


def test_borrar_cuenta_sin_movimientos(api):
    c = api.cuenta("Temporal")
    r = api.delete(f"/cuentas/{c['id']}")
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.CUENTA_ELIMINADA
    assert api.get("/cuentas").json() == []


def test_archivar_cuenta_con_movimientos_y_saldo_cero(api):
    c = api.cuenta("Caja")
    api.mov("INGRESO", c["id"], 100)
    api.mov("GASTO", c["id"], 100)
    r = api.delete(f"/cuentas/{c['id']}")
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.CUENTA_ARCHIVADA
    assert api.get("/cuentas").json() == []
    archivadas = api.get("/cuentas", params={"incluir_archivadas": True}).json()
    assert archivadas[0]["activa"] is False
    # El histórico conserva los movimientos (CU-11).
    assert api.get("/movimientos").json()["total"] == 2


def test_no_se_archiva_con_saldo(api):
    c = api.cuenta("Caja")
    api.mov("INGRESO", c["id"], 100)
    r = api.delete(f"/cuentas/{c['id']}")
    assert r.status_code == 409
    assert r.json()["mensaje"] == mensajes.CUENTA_CON_SALDO


def test_al_borrar_la_principal_se_reasigna(api):
    a = api.cuenta("A")
    b = api.cuenta("B")
    api.delete(f"/cuentas/{a['id']}")
    assert api.get("/cuentas").json()[0]["id"] == b["id"]
    assert api.get("/cuentas").json()[0]["es_principal"] is True


def test_cuentas_ajenas_no_se_ven_ni_se_tocan(api, otro):
    c = api.cuenta("De Ana")
    assert otro.get("/cuentas").json() == []
    assert otro.patch(f"/cuentas/{c['id']}", {"alias": "X"}).status_code == 404
    assert otro.delete(f"/cuentas/{c['id']}").status_code == 404
    assert api.get("/cuentas").json()[0]["alias"] == "De Ana"


def test_requiere_autenticacion(client):
    assert client.get("/api/cuentas").status_code == 401
    assert client.get("/api/movimientos").status_code == 401
    assert client.get("/api/balances").status_code == 401


def test_categorias_del_sistema(api):
    nombres = [c["nombre"] for c in api.get("/categorias").json()]
    assert set(nombres) == {
        "Alimentación",
        "Transporte",
        "Servicios",
        "Entretenimiento",
        "Impuestos",
        "Salud",
        "Otros",
    }
    assert nombres[-1] == "Otros"
