"""CU-19 (agregado): importar movimientos desde CSV/Excel. Solo datos sintéticos."""

import io
from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core import mensajes
from app.db import get_engine
from app.models import Auditoria, Movimiento
from app.services import saldos
from app.services.importacion import parse_fecha, parse_importe

CSV_BASICO = (
    "Fecha;Descripción;Monto\n"
    "05/11/2026;Supermercado;-1.234,56\n"
    "06/11/2026;Sueldo;100.000,00\n"
    "07/11/2026;Colectivo;-500\n"
)


def _subir(api, contenido: bytes | str, nombre="datos.csv", cuenta_id=None, filas=None):
    if isinstance(contenido, str):
        contenido = contenido.encode("utf-8")
    data = {}
    if cuenta_id:
        data["cuenta_id"] = cuenta_id
    url = "/api/movimientos/importar/previsualizar"
    if filas is not None:
        url = "/api/movimientos/importar"
        data["filas"] = ",".join(str(n) for n in filas)
    return api.client.post(
        url, files={"archivo": (nombre, contenido)}, data=data, headers=api.headers
    )


def _xlsx(filas: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    for f in filas:
        ws.append(f)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ interpretación de valores
@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("-1.234,56", Decimal("-1234.56")),
        ("1,234.56", Decimal("1234.56")),
        ("$ 1.500", Decimal("1500")),
        ("US$ 12,99", Decimal("12.99")),
        ("(500,00)", Decimal("-500.00")),
        ("750-", Decimal("-750")),
        ("1.234.567", Decimal("1234567")),
        ("10,555", Decimal("10555")),
        ("10.5", Decimal("10.5")),
        (1234.5, Decimal("1234.50")),
        (0.1 + 0.2, Decimal("0.30")),
        ("", None),
    ],
)
def test_parse_importe(texto, esperado):
    assert parse_importe(texto) == esperado


# "10,555" es ambiguo (miles o 3 decimales): se interpreta como miles, ver test_parse_importe.
@pytest.mark.parametrize("texto", ["abc", "1,2,3,4x", "12.345,678", "1.5.5,5,5"])
def test_parse_importe_invalido(texto):
    with pytest.raises(ValueError):
        parse_importe(texto)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("05/11/2026", date(2026, 11, 5)),
        ("5/11/26", date(2026, 11, 5)),
        ("2026-11-05", date(2026, 11, 5)),
        ("05-11-2026", date(2026, 11, 5)),
        ("05/11/2026 14:30", date(2026, 11, 5)),
        (datetime(2026, 11, 5, 10, 0), date(2026, 11, 5)),
        (46331, date(2026, 11, 5)),  # número de serie de Excel
        ("31/02/2026", None),
        ("ayer", None),
    ],
)
def test_parse_fecha(valor, esperado):
    assert parse_fecha(valor) == esperado


# ------------------------------------------------------------------ vista previa
def test_previsualizar_csv_con_signo(api):
    c = api.cuenta("Caja")
    r = _subir(api, CSV_BASICO, cuenta_id=c["id"])
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["columnas"] == {"fecha": "Fecha", "descripcion": "Descripción", "monto": "Monto"}
    assert (v["total"], v["validas"], v["con_error"], v["duplicadas"]) == (3, 3, 0, 0)
    f = v["filas"]
    assert [x["numero"] for x in f] == [2, 3, 4]
    # Sin columna de categoría: CU-05 la asigna automáticamente.
    assert (f[0]["tipo"], f[0]["monto"]) == ("GASTO", "1234.56")
    assert (f[0]["categoria_nombre"], f[0]["categoria_metodo"]) == ("Alimentación", "MODELO")
    assert (f[1]["tipo"], f[1]["monto"], f[1]["categoria_nombre"]) == ("INGRESO", "100000.00", None)
    assert f[0]["moneda"] == "ARS" and f[0]["cuenta_alias"] == "Caja"
    # La vista previa no guarda nada.
    assert api.get("/movimientos").json()["total"] == 0


def test_csv_con_coma_y_punto_decimal(api):
    c = api.cuenta()
    csv = 'fecha,descripcion,importe\n2026-11-05,Cafe,-3.50\n2026-11-06,Venta,"1,250.00"\n'
    v = _subir(api, csv, cuenta_id=c["id"]).json()
    assert [x["monto"] for x in v["filas"]] == ["3.50", "1250.00"]


def test_csv_latin1_con_columnas_debito_credito(api):
    c = api.cuenta()
    csv = (
        "Fecha;Concepto;Débito;Crédito\n"
        "05/11/2026;Compra en almacén;1.500,00;\n"
        "06/11/2026;Transferencia recibida;;20.000,00\n"
    )
    v = _subir(api, csv.encode("cp1252"), cuenta_id=c["id"]).json()
    assert [(x["tipo"], x["monto"]) for x in v["filas"]] == [
        ("GASTO", "1500.00"),
        ("INGRESO", "20000.00"),
    ]
    assert v["filas"][0]["descripcion"] == "Compra en almacén"


def test_columnas_tipo_moneda_categoria_y_cuenta(api):
    api.cuenta("Caja")
    api.cuenta("Visa", tipo="TARJETA_CREDITO")
    csv = (
        "Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto\n"
        "05/11/2026;Gasto;Uber;transporte;visa;USD;-12,99\n"
        "06/11/2026;Ingreso;Freelance;;Caja;ARS;50000\n"
    )
    v = _subir(api, csv).json()  # sin cuenta por defecto: viene en el archivo
    f = v["filas"]
    assert (f[0]["cuenta_alias"], f[0]["moneda"], f[0]["categoria_nombre"]) == (
        "Visa",
        "USD",
        "Transporte",
    )
    assert f[0]["monto"] == "12.99"
    assert (f[1]["cuenta_alias"], f[1]["tipo"]) == ("Caja", "INGRESO")


def test_errores_por_fila(api):
    c = api.cuenta()
    csv = (
        "Fecha;Descripción;Monto;Moneda;Cuenta\n"
        "32/13/2026;Fecha mala;-10;;\n"
        "10/12/2026;Futura;-10;;\n"
        "05/11/2026;Monto malo;abc;;\n"
        "05/11/2026;Cero;0;;\n"
        "05/11/2026;Moneda rara;-10;BTC;\n"
        "05/11/2026;Cuenta rara;-10;;Inexistente\n"
        "05/11/2026;Bien;-10;;\n"
    )
    v = _subir(api, csv, cuenta_id=c["id"]).json()
    assert (v["validas"], v["con_error"]) == (1, 6)
    errores = {x["descripcion"]: x["errores"][0] for x in v["filas"] if x["errores"]}
    assert "Fecha inválida" in errores["Fecha mala"]
    assert "futura" in errores["Futura"]
    assert errores["Monto malo"] == mensajes.MONTO_INVALIDO
    assert errores["Cero"] == mensajes.MONTO_INVALIDO
    assert "Moneda" in errores["Moneda rara"]
    assert "Inexistente" in errores["Cuenta rara"]


def test_categoria_desconocida_se_categoriza_automaticamente_con_aviso(api):
    c = api.cuenta()
    csv = "Fecha;Monto;Categoría;Descripción\n05/11/2026;-10;Mascotas;zzz\n"
    f = _subir(api, csv, cuenta_id=c["id"]).json()["filas"][0]
    assert f["estado"] == "VALIDA"
    assert f["categoria_nombre"] == "Otros"  # "zzz" no permite identificarla (CU-05 A1)
    assert f["categoria_metodo"] == "OTROS"
    assert "Mascotas" in f["avisos"][0]


def test_categoria_del_archivo_se_respeta_como_manual(api):
    c = api.cuenta()
    csv = "Fecha;Monto;Categoría;Descripción\n05/11/2026;-10;Salud;Uber al centro\n"
    f = _subir(api, csv, cuenta_id=c["id"]).json()["filas"][0]
    assert (f["categoria_nombre"], f["categoria_metodo"]) == ("Salud", "MANUAL")
    _subir(api, csv, cuenta_id=c["id"], filas=[2])
    m = api.get("/movimientos").json()["items"][0]
    assert (m["categoria_nombre"], m["categoria_origen"]) == ("Salud", "MANUAL")


def test_descripcion_larga_se_recorta(api):
    c = api.cuenta()
    csv = f"Fecha;Monto;Descripción\n05/11/2026;-10;{'x' * 250}\n"
    f = _subir(api, csv, cuenta_id=c["id"]).json()["filas"][0]
    assert len(f["descripcion"]) == 200 and f["avisos"]


def test_xlsx_con_fechas_y_numeros_nativos(api):
    c = api.cuenta()
    contenido = _xlsx(
        [
            ["Fecha", "Descripción", "Importe"],
            [datetime(2026, 11, 5), "Farmacia", -2500.5],
            [None, None, None],  # fila vacía: se ignora
            [datetime(2026, 11, 6), "Reintegro", 1000],
        ]
    )
    v = _subir(api, contenido, nombre="extracto.xlsx", cuenta_id=c["id"]).json()
    assert [(x["numero"], x["tipo"], x["monto"]) for x in v["filas"]] == [
        (2, "GASTO", "2500.50"),
        (4, "INGRESO", "1000.00"),
    ]


def test_duplicados_en_la_base_y_en_el_archivo(api):
    c = api.cuenta()
    api.mov(
        "GASTO",
        c["id"],
        "1234.56",
        descripcion="Supermercado",
        fecha="2026-11-05",
        confirmar_retroactivo=True,
    )
    csv = CSV_BASICO + "07/11/2026;Colectivo;-500\n"
    v = _subir(api, csv, cuenta_id=c["id"]).json()
    estados = [(x["descripcion"], x["estado"]) for x in v["filas"]]
    assert estados == [
        ("Supermercado", "DUPLICADO"),
        ("Sueldo", "VALIDA"),
        ("Colectivo", "VALIDA"),
        ("Colectivo", "DUPLICADO"),
    ]


# ------------------------------------------------------------------ errores de archivo
def test_columnas_obligatorias(api):
    c = api.cuenta()
    r = _subir(api, "Descripcion;Monto\nAlgo;10\n", cuenta_id=c["id"])
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.IMPORTAR_COLUMNAS_FALTANTES


def test_falta_cuenta(api):
    api.cuenta()
    r = _subir(api, CSV_BASICO)
    assert r.json()["mensaje"] == mensajes.IMPORTAR_FALTA_CUENTA


def test_cuenta_ajena(api, otro):
    ajena = otro.cuenta()
    r = _subir(api, CSV_BASICO, cuenta_id=ajena["id"])
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.INGRESO_CUENTA_NO_DISPONIBLE


@pytest.mark.parametrize(
    ("nombre", "contenido", "mensaje"),
    [
        ("datos.xls", b"cualquier cosa", mensajes.IMPORTAR_FORMATO_NO_SOPORTADO),
        ("datos.xlsx", b"esto no es un zip", mensajes.IMPORTAR_ARCHIVO_ILEGIBLE),
        ("datos.csv", b"", mensajes.IMPORTAR_ARCHIVO_VACIO),
        ("datos.csv", b"Fecha;Monto\n", mensajes.IMPORTAR_ARCHIVO_VACIO),
    ],
)
def test_archivos_invalidos(api, nombre, contenido, mensaje):
    c = api.cuenta()
    r = _subir(api, contenido, nombre=nombre, cuenta_id=c["id"])
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensaje


def test_archivo_demasiado_grande(api):
    c = api.cuenta()
    r = _subir(api, b"x" * (2 * 1024 * 1024 + 10), cuenta_id=c["id"])
    assert r.status_code == 413


def test_demasiadas_filas(api):
    c = api.cuenta()
    csv = "Fecha;Monto\n" + "05/11/2026;-1\n" * 5001
    assert (
        _subir(api, csv, cuenta_id=c["id"]).json()["mensaje"] == mensajes.IMPORTAR_DEMASIADAS_FILAS
    )


def test_requiere_sesion(client):
    r = client.post("/api/movimientos/importar/previsualizar", files={"archivo": ("a.csv", b"x")})
    assert r.status_code == 401


# ------------------------------------------------------------------ importar
def test_importar_filas_elegidas_actualiza_saldos(api):
    c = api.cuenta("Caja", saldo_inicial=1000)
    r = _subir(api, CSV_BASICO, cuenta_id=c["id"], filas=[2, 3])
    assert r.status_code == 201, r.text
    assert r.json()["cantidad"] == 2
    assert r.json()["mensaje"] == mensajes.IMPORTAR_OK.format(2)
    assert api.saldos(c["id"]) == {"ARS": "99765.44"}  # 1000 - 1234,56 + 100000
    movs = api.get("/movimientos", params={"q": "Supermercado"}).json()["items"]
    assert movs[0]["origen"] == "OTRO"
    assert movs[0]["fecha"].startswith("2026-11-05")


def test_importar_fila_con_errores_rechaza_todo(api):
    c = api.cuenta()
    csv = CSV_BASICO + "99/99/2026;Mala;-1\n"
    r = _subir(api, csv, cuenta_id=c["id"], filas=[2, 5])
    assert r.status_code == 422
    assert "fila 5" in r.json()["mensaje"]
    assert api.get("/movimientos").json()["total"] == 0


def test_importar_sin_filas(api):
    c = api.cuenta()
    assert _subir(api, CSV_BASICO, cuenta_id=c["id"], filas=[]).json()["mensaje"] == (
        mensajes.IMPORTAR_SIN_FILAS
    )


def test_importar_es_todo_o_nada(api, monkeypatch):
    c = api.cuenta("Caja", saldo_inicial=1000)
    original = saldos.aplicar
    llamadas = {"n": 0}

    def falla_en_la_tercera(*a, **k):
        llamadas["n"] += 1
        if llamadas["n"] == 3:
            raise OperationalError("UPDATE", {}, Exception("caída simulada"))
        return original(*a, **k)

    monkeypatch.setattr(saldos, "aplicar", falla_en_la_tercera)
    r = _subir(api, CSV_BASICO, cuenta_id=c["id"], filas=[2, 3, 4])
    monkeypatch.undo()
    assert r.status_code == 500
    assert mensajes.IMPORTAR_NADA in r.json()["mensaje"]
    assert api.saldos(c["id"]) == {"ARS": "1000.00"}
    assert api.get("/movimientos").json()["total"] == 1  # solo el saldo inicial


def test_deshacer_importacion(api):
    c = api.cuenta("Caja", saldo_inicial=1000)
    lote = _subir(api, CSV_BASICO, cuenta_id=c["id"], filas=[2, 3, 4]).json()["lote"]
    lotes = api.get("/importaciones").json()
    assert lotes[0]["lote"] == lote and lotes[0]["cantidad"] == 3

    r = api.delete(f"/importaciones/{lote}")
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.IMPORTAR_DESHECHA.format(3)
    assert api.saldos(c["id"]) == {"ARS": "1000.00"}
    assert api.get("/movimientos").json()["total"] == 1
    assert api.delete(f"/importaciones/{lote}").status_code == 404


def test_no_se_puede_deshacer_un_lote_ajeno(api, otro):
    c = api.cuenta()
    lote = _subir(api, CSV_BASICO, cuenta_id=c["id"], filas=[2]).json()["lote"]
    assert otro.delete(f"/importaciones/{lote}").status_code == 404
    assert api.get("/movimientos").json()["total"] == 1


def test_ida_y_vuelta_exportar_e_importar(api, otro):
    c = api.cuenta("Caja")
    api.mov("INGRESO", c["id"], "5000", descripcion="Sueldo")
    api.mov(
        "GASTO", c["id"], "1234.50", descripcion="Súper", categoria_id=api.categoria("Alimentación")
    )
    csv = api.get("/movimientos/exportar").content

    destino = otro.cuenta("Caja")  # mismo alias en la cuenta del otro usuario
    v = _subir(otro, csv, nombre="export.csv").json()
    assert v["validas"] == 2
    assert {(x["tipo"], x["monto"], x["categoria_nombre"]) for x in v["filas"]} == {
        ("INGRESO", "5000.00", None),
        ("GASTO", "1234.50", "Alimentación"),
    }
    _subir(otro, csv, nombre="export.csv", filas=[f["numero"] for f in v["filas"]])
    assert otro.saldos(destino["id"]) == {"ARS": "3765.50"}


def test_plantilla(api):
    r = api.get("/movimientos/plantilla")
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    texto = r.content.decode("utf-8-sig")
    assert texto.startswith("Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto")
    c = api.cuenta()
    v = _subir(api, r.content, nombre="plantilla.csv", cuenta_id=c["id"]).json()
    assert v["validas"] == 3


def test_auditoria_de_importacion_sin_datos_de_filas(api):
    c = api.cuenta()
    _subir(api, CSV_BASICO, cuenta_id=c["id"], filas=[2, 3, 4])
    with Session(get_engine()) as s:
        filas = list(s.scalars(select(Auditoria).where(Auditoria.entidad == "importacion")))
        n_altas = s.scalar(
            select(func.count())
            .select_from(Auditoria)
            .where(Auditoria.accion == "MOVIMIENTO_CREADO")
        )
        n_movs = s.scalar(select(func.count()).select_from(Movimiento))
    assert [a.accion for a in filas] == ["IMPORTACION"]
    assert filas[0].detalle == {"cantidad": 3}
    assert n_movs == 3 and n_altas == 0  # se audita el lote, no cada fila
