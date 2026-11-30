"""CU-01/02/03 (registrar), CU-04 (balance atómico), CU-14 (modificar) y baja."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.models import Auditoria, Movimiento
from app.services import movimientos as svc
from app.services import saldos


# ------------------------------------------------------------------ CU-02 ingreso
def test_ingreso_incrementa_el_balance(api):
    c = api.cuenta()
    r = api.mov("INGRESO", c["id"], "1500.25", descripcion="Sueldo")
    assert r.status_code == 201
    body = r.json()
    assert body["mensaje"] == mensajes.INGRESO_OK
    assert body["saldo_resultante"] == "1500.25"
    assert body["advertencia"] is None
    m = body["movimiento"]
    assert m["moneda"] == "ARS" and m["categoria_id"] is None and m["origen"] == "MANUAL"
    assert api.saldos(c["id"]) == {"ARS": "1500.25"}


@pytest.mark.parametrize("monto", [0, -5, "abc", "10.555", "", None, True, "1e30"])
def test_a1_monto_invalido(api, monto):
    c = api.cuenta()
    r = api.mov("INGRESO", c["id"], monto)
    assert r.status_code == 422
    assert r.json()["mensaje"] in (mensajes.MONTO_INVALIDO, mensajes.MOVIMIENTO_DATOS_INVALIDOS)
    assert api.saldos(c["id"]) == {"ARS": "0.00"}


def test_a1_monto_con_coma_decimal(api):
    c = api.cuenta()
    assert api.mov("INGRESO", c["id"], "10,50").status_code == 201
    assert api.saldos(c["id"]) == {"ARS": "10.50"}


def test_a2_ingreso_cuenta_inexistente_o_ajena(api, otro):
    ajena = otro.cuenta("De Beto")
    for cuenta_id in (ajena["id"], "00000000-0000-0000-0000-000000000000"):
        r = api.mov("INGRESO", cuenta_id, 100)
        assert r.status_code == 422
        assert r.json()["mensaje"] == mensajes.INGRESO_CUENTA_NO_DISPONIBLE
    assert otro.saldos(ajena["id"]) == {"ARS": "0.00"}


def test_cu01_datos_incompletos(api):
    r = api.post("/movimientos", {"tipo": "INGRESO"})
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.MOVIMIENTO_DATOS_INVALIDOS


def test_cu01_tipo_o_moneda_invalidos(api):
    c = api.cuenta()
    assert api.mov("TRANSFERENCIA", c["id"], 10).json()["mensaje"] == (
        mensajes.MOVIMIENTO_DATOS_INVALIDOS
    )
    assert api.mov("INGRESO", c["id"], 10, moneda="BTC").status_code == 422


def test_descripcion_maximo_200(api):
    c = api.cuenta()
    assert api.mov("INGRESO", c["id"], 10, descripcion="x" * 200).status_code == 201
    assert api.mov("INGRESO", c["id"], 10, descripcion="x" * 201).status_code == 422


# ------------------------------------------------------------------ CU-03 gasto
def test_gasto_reduce_el_balance_y_queda_en_otros(api):
    c = api.cuenta(saldo_inicial=1000)
    r = api.mov("GASTO", c["id"], 300, descripcion="Algo")
    assert r.status_code == 201
    assert r.json()["mensaje"] == mensajes.GASTO_OK
    assert r.json()["movimiento"]["categoria_nombre"] == "Otros"
    assert r.json()["movimiento"]["estado"] == "CATEGORIZADA"
    assert api.saldos(c["id"]) == {"ARS": "700.00"}


def test_gasto_con_categoria_elegida(api):
    c = api.cuenta(saldo_inicial=1000)
    r = api.mov("GASTO", c["id"], 50, categoria_id=api.categoria("Transporte"))
    assert r.json()["movimiento"]["categoria_nombre"] == "Transporte"


def test_ingreso_no_lleva_categoria(api):
    c = api.cuenta()
    r = api.mov("INGRESO", c["id"], 50, categoria_id=api.categoria("Transporte"))
    assert r.status_code == 422


def test_a2_advertencia_saldo_insuficiente_pero_se_registra(api):
    c = api.cuenta(saldo_inicial=100)
    r = api.mov("GASTO", c["id"], 100)  # queda en cero
    assert r.status_code == 201
    assert r.json()["advertencia"] == mensajes.ADVERTENCIA_SALDO_INSUFICIENTE
    r = api.mov("GASTO", c["id"], 50)  # queda negativo
    assert r.json()["advertencia"] == mensajes.ADVERTENCIA_SALDO_INSUFICIENTE
    assert api.saldos(c["id"]) == {"ARS": "-50.00"}


def test_sin_advertencia_si_queda_saldo(api):
    c = api.cuenta(saldo_inicial=100)
    assert api.mov("GASTO", c["id"], 99.99).json()["advertencia"] is None


def test_tarjeta_de_credito_no_advierte(api):
    t = api.cuenta("Visa", tipo="TARJETA_CREDITO")
    assert api.mov("GASTO", t["id"], 500).json()["advertencia"] is None


def test_a3_origen_no_disponible(api, otro):
    ajena = otro.cuenta()
    r = api.mov("GASTO", ajena["id"], 10)
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.GASTO_ORIGEN_NO_DISPONIBLE


def test_a3_cuenta_archivada_no_disponible(api):
    c = api.cuenta()
    api.mov("INGRESO", c["id"], 10)
    api.mov("GASTO", c["id"], 10)
    api.delete(f"/cuentas/{c['id']}")
    assert api.mov("GASTO", c["id"], 10).json()["mensaje"] == mensajes.GASTO_ORIGEN_NO_DISPONIBLE


# ------------------------------------------------------------------ fechas
def test_retroactivo_requiere_confirmacion(api):
    c = api.cuenta()
    r = api.mov("INGRESO", c["id"], 10, fecha="2026-11-20")
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.RETROACTIVO_SIN_CONFIRMAR
    r = api.mov("INGRESO", c["id"], 10, fecha="2026-11-20", confirmar_retroactivo=True)
    assert r.status_code == 201
    assert r.json()["movimiento"]["fecha"].startswith("2026-11-20")


def test_hoy_no_es_retroactivo(api):
    c = api.cuenta()  # el reloj de los tests está en 2026-12-01 09:00 (hora argentina)
    assert api.mov("INGRESO", c["id"], 10, fecha="2026-12-01").status_code == 201


def test_fecha_futura_rechazada(api):
    c = api.cuenta()
    r = api.mov("INGRESO", c["id"], 10, fecha="2026-12-02T10:00:00-03:00")
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.FECHA_FUTURA


# ------------------------------------------------------------------ multimoneda
def test_balances_por_moneda_independientes(api):
    t = api.cuenta("Visa", tipo="TARJETA_CREDITO")
    api.mov("GASTO", t["id"], 1000)
    api.mov("GASTO", t["id"], "12.99", moneda="USD")
    assert api.saldos(t["id"]) == {"ARS": "-1000.00", "USD": "-12.99"}


# ------------------------------------------------------------------ CU-04 atomicidad
def test_cu04_falla_al_actualizar_balance_no_deja_cambios(api, monkeypatch):
    c = api.cuenta(saldo_inicial=500)

    def falla(*_a, **_k):
        raise OperationalError("UPDATE saldo_cuenta", {}, Exception("disco lleno (simulado)"))

    monkeypatch.setattr(saldos, "aplicar", falla)
    r = api.mov("GASTO", c["id"], 100)
    assert r.status_code == 500
    assert r.json()["mensaje"] == mensajes.BALANCE_ERROR
    monkeypatch.undo()

    assert api.saldos(c["id"]) == {"ARS": "500.00"}
    assert api.get("/movimientos").json()["total"] == 1  # solo el saldo inicial


def test_cu04_concurrencia_sin_perder_actualizaciones(api, clock):
    c = api.cuenta(saldo_inicial=1000)
    usuario_id = api.get("/me").json()["id"]

    def gastar(_: int) -> None:
        with Session(get_engine()) as s:
            svc.registrar(
                s,
                usuario_id=usuario_id,
                tipo="GASTO",
                cuenta_id=c["id"],
                monto="10",
                moneda=None,
                descripcion=None,
                categoria_id=None,
                fecha=None,
                confirmar_retroactivo=False,
                ahora=clock.now(),
                ip=None,
            )

    with ThreadPoolExecutor(max_workers=10) as pool:
        list(pool.map(gastar, range(20)))
    assert api.saldos(c["id"]) == {"ARS": "800.00"}


# ------------------------------------------------------------------ CU-14 modificar
def _crear(api, tipo="GASTO", monto=100, **extra):
    c = extra.pop("cuenta", None) or api.cuenta(saldo_inicial=1000)
    r = api.mov(tipo, c["id"], monto, **extra)
    assert r.status_code == 201, r.text
    return c, r.json()["movimiento"]


def test_modificar_monto_recalcula(api):
    c, m = _crear(api, monto=100)
    r = api.patch(f"/movimientos/{m['id']}", {"monto": "250"})
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.MODIFICAR_OK
    assert api.saldos(c["id"]) == {"ARS": "750.00"}


def test_modificar_tipo_revierte_y_aplica(api):
    c, m = _crear(api, monto=100)  # 1000 - 100 = 900
    r = api.patch(f"/movimientos/{m['id']}", {"tipo": "INGRESO"})
    assert r.status_code == 200
    assert r.json()["movimiento"]["categoria_id"] is None
    assert api.saldos(c["id"]) == {"ARS": "1100.00"}
    r = api.patch(f"/movimientos/{m['id']}", {"tipo": "GASTO"})
    assert r.json()["movimiento"]["categoria_nombre"] == "Otros"
    assert api.saldos(c["id"]) == {"ARS": "900.00"}


def test_modificar_moneda(api):
    c, m = _crear(api, monto=100)
    api.patch(f"/movimientos/{m['id']}", {"moneda": "USD"})
    assert api.saldos(c["id"]) == {"ARS": "1000.00", "USD": "-100.00"}


def test_modificar_cuenta(api):
    a, m = _crear(api, monto=100)
    b = api.cuenta("Otra")
    r = api.patch(f"/movimientos/{m['id']}", {"cuenta_id": b["id"]})
    assert r.json()["movimiento"]["cuenta_alias"] == "Otra"
    assert api.saldos(a["id"]) == {"ARS": "1000.00"}
    assert api.saldos(b["id"]) == {"ARS": "-100.00"}


def test_modificar_descripcion_fecha_y_categoria(api):
    _, m = _crear(api, descripcion="Viejo")
    r = api.patch(
        f"/movimientos/{m['id']}",
        {"descripcion": "Nuevo", "fecha": "2026-11-15", "categoria_id": api.categoria("Salud")},
    )
    mov = r.json()["movimiento"]
    assert mov["descripcion"] == "Nuevo"
    assert mov["fecha"].startswith("2026-11-15")
    assert mov["categoria_nombre"] == "Salud"


def test_a1_modificar_datos_invalidos(api):
    c, m = _crear(api, monto=100)
    for cambio in (
        {"monto": 0},
        {"monto": "x"},
        {"moneda": "BTC"},
        {"tipo": "AJUSTE"},
        {"fecha": "2030-01-01"},
    ):
        r = api.patch(f"/movimientos/{m['id']}", cambio)
        assert r.status_code == 422, cambio
        assert r.json()["mensaje"] == mensajes.MODIFICAR_DATOS_INVALIDOS
    assert api.saldos(c["id"]) == {"ARS": "900.00"}


def test_a2_movimiento_ajeno_o_inexistente(api, otro):
    _, m = _crear(api)
    for quien, mov_id in ((otro, m["id"]), (api, "00000000-0000-0000-0000-000000000000")):
        r = quien.patch(f"/movimientos/{mov_id}", {"monto": 1})
        assert r.status_code == 404
        assert r.json()["mensaje"] == mensajes.MOVIMIENTO_NO_ENCONTRADO
        assert quien.get(f"/movimientos/{mov_id}").status_code == 404
        assert quien.delete(f"/movimientos/{mov_id}").status_code == 404


def test_a3_error_de_persistencia_sin_cambios_parciales(api, monkeypatch):
    c, m = _crear(api, monto=100)
    llamadas = {"n": 0}
    original = saldos.aplicar

    def falla_en_la_segunda(*a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise OperationalError("UPDATE", {}, Exception("caída simulada"))
        return original(*a, **k)

    monkeypatch.setattr(saldos, "aplicar", falla_en_la_segunda)
    r = api.patch(f"/movimientos/{m['id']}", {"monto": 300})
    monkeypatch.undo()
    assert r.status_code == 500
    assert r.json()["mensaje"] == mensajes.MODIFICAR_ERROR_PERSISTENCIA
    assert api.saldos(c["id"]) == {"ARS": "900.00"}
    assert api.get(f"/movimientos/{m['id']}").json()["monto"] == "100.00"


def test_a4_sin_cambios(api):
    _, m = _crear(api, monto=100, descripcion="Igual")
    r = api.patch(f"/movimientos/{m['id']}", {"monto": "100.00", "descripcion": "Igual"})
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.MODIFICAR_SIN_CAMBIOS


# ------------------------------------------------------------------ baja
def test_eliminar_revierte_el_balance(api):
    c, m = _crear(api, monto=100)
    r = api.delete(f"/movimientos/{m['id']}")
    assert r.status_code == 200
    assert api.saldos(c["id"]) == {"ARS": "1000.00"}
    assert api.get(f"/movimientos/{m['id']}").status_code == 404


# ------------------------------------------------------------------ auditoría
def test_auditoria_de_movimientos_sin_datos_financieros(api):
    c, m = _crear(api, monto="1234.56", descripcion="Compra secreta")
    api.patch(f"/movimientos/{m['id']}", {"monto": "999.99"})
    api.delete(f"/movimientos/{m['id']}")
    with Session(get_engine()) as s:
        filas = list(s.scalars(select(Auditoria).where(Auditoria.entidad == "movimiento")))
    acciones = [a.accion for a in filas]
    assert acciones.count("MOVIMIENTO_CREADO") == 2  # saldo inicial + gasto
    assert "MOVIMIENTO_MODIFICADO" in acciones
    assert "MOVIMIENTO_ELIMINADO" in acciones
    volcado = " ".join(str(a.detalle) for a in filas)
    for sensible in ("1234", "999", "Compra secreta", "1000"):
        assert sensible not in volcado
    modificado = next(a for a in filas if a.accion == "MOVIMIENTO_MODIFICADO")
    assert modificado.detalle == {"motivo": "monto"}


def test_no_quedan_movimientos_de_otro_usuario_en_la_base(api, otro):
    otro.mov("INGRESO", otro.cuenta()["id"], 10)
    api.mov("INGRESO", api.cuenta()["id"], 10)
    assert api.get("/movimientos").json()["total"] == 1
    with Session(get_engine()) as s:
        assert s.scalar(select(func.count()).select_from(Movimiento)) == 2


def test_parse_monto_redondea_a_dos_decimales():
    assert svc.parse_monto("10") == Decimal("10.00")
    assert svc.parse_monto(10.5) == Decimal("10.50")
