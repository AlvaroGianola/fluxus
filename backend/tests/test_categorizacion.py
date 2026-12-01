"""Fase 4 — CU-05 Categorizar gasto (H0006, H0007, H0008)."""

import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from alembic import command
from app.core import mensajes
from app.db import get_engine
from app.ml.dataset import NOMBRES_PRUEBA, generar
from app.ml.texto import clave_historial, normalizar, para_modelo
from app.models import CategorizacionAutomatica, Movimiento
from app.services import categorizacion
from tests.conftest import alembic_config


# ------------------------------------------------------------------ texto y dataset (H0007)
def test_normalizacion():
    assert normalizar("Café  Martínez Nº 12!") == "cafe martinez no"
    assert para_modelo("COMPRA TARJ 1234 COTO SUC 12") == "coto"
    assert para_modelo("MERPAGO*UBER") == "uber"
    assert clave_historial("DEB AUT Netflix") == clave_historial("netflix")


def test_dataset_determinista_y_documentado():
    a, b = generar(n_por_categoria=50), generar(n_por_categoria=50)
    assert a.huella() == b.huella()
    assert generar(n_por_categoria=50, semilla=1).huella() != a.huella()
    categorias = {c for _, c in a.entrenamiento}
    assert len(categorias) == 7 and "Otros" in categorias


def test_nombres_de_prueba_nunca_aparecen_en_entrenamiento():
    d = generar(n_por_categoria=200)
    textos = " ".join(normalizar(t) for t, _ in d.entrenamiento)
    for nombre in NOMBRES_PRUEBA:
        assert f" {nombre} " not in f" {textos} ", nombre


# ------------------------------------------------------------------ modelo (H0008)
def test_modelo_cumple_precision_minima_en_comercios_no_vistos():
    modelo = categorizacion.get_modelo()
    assert modelo is not None
    m = modelo.metricas
    assert m["prueba_no_vistos"]["precision_con_umbral"] >= 0.85
    assert m["prueba_vistos"]["precision_con_umbral"] >= 0.85
    assert m["dataset_huella"] and modelo.version.startswith("tfidf-logreg-")


@pytest.mark.parametrize(
    ("descripcion", "categoria"),
    [
        ("MERPAGO*UBER", "Transporte"),
        ("COMPRA TARJ 4521 SUPERMERCADO EL SOL", "Alimentación"),
        ("DEB AUT EDENOR", "Servicios"),
        ("Farmacity suc 12", "Salud"),
        ("CINEMARK PALERMO", "Entretenimiento"),
        ("Pago ABL", "Impuestos"),
        ("zapatillas", "Otros"),
    ],
)
def test_predicciones_tipicas(descripcion, categoria):
    nombre, confianza = categorizacion.get_modelo().predecir(descripcion)
    assert nombre == categoria
    assert 0 < confianza <= 1


# ------------------------------------------------------------------ orden de decisión
def _ctx(api):
    usuario_id = uuid.UUID(api.get("/me").json()["id"])
    with Session(get_engine()) as s:
        return categorizacion.armar_contexto(s, usuario_id)


def test_sin_descripcion_va_a_otros(api):
    s = categorizacion.sugerir(_ctx(api), None)
    assert (s.categoria.nombre, s.metodo) == ("Otros", "OTROS")


def test_umbral_alto_deja_en_otros(api, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "nlp_umbral", 0.999)
    s = categorizacion.sugerir(_ctx(api), "MERPAGO*UBER")
    assert (s.categoria.nombre, s.metodo) == ("Otros", "OTROS")
    assert s.confianza > 0


def test_regla_gana_sobre_historial_y_modelo(api):
    c = api.cuenta()
    salud = api.categoria("Salud")
    api.mov("GASTO", c["id"], 10, descripcion="Uber", categoria_id=api.categoria("Impuestos"))
    api.post(
        "/reglas",
        {"nombre": "Uber es salud", "condiciones": {"palabras": ["uber"]}, "categoria_id": salud},
    )
    s = categorizacion.sugerir(_ctx(api), "Uber")
    assert (s.categoria.nombre, s.metodo) == ("Salud", "REGLA")


def test_historial_gana_sobre_el_modelo(api):
    c = api.cuenta()
    api.mov("GASTO", c["id"], 10, descripcion="MERPAGO*UBER", categoria_id=api.categoria("Salud"))
    s = categorizacion.sugerir(_ctx(api), "merpago uber")
    assert (s.categoria.nombre, s.metodo, s.confianza) == ("Salud", "HISTORIAL", Decimal("0.95"))


# ------------------------------------------------------------------ integración CU-03 / CU-05
def test_gasto_sin_categoria_se_categoriza_automaticamente(api):
    c = api.cuenta(saldo_inicial=1000)
    m = api.mov("GASTO", c["id"], 100, descripcion="MERPAGO*UBER").json()["movimiento"]
    assert m["categoria_nombre"] == "Transporte"
    assert m["categoria_origen"] == "MODELO"
    assert Decimal(m["categoria_confianza"]) >= Decimal("0.55")
    with Session(get_engine()) as s:
        fila = s.scalar(select(CategorizacionAutomatica))
    assert fila.metodo == "MODELO" and fila.modelo_utilizado.startswith("tfidf-logreg-")
    assert fila.corregida is False


def test_gasto_con_categoria_elegida_es_manual(api):
    c = api.cuenta()
    m = api.mov(
        "GASTO", c["id"], 10, descripcion="Uber", categoria_id=api.categoria("Salud")
    ).json()["movimiento"]
    assert (m["categoria_nombre"], m["categoria_origen"]) == ("Salud", "MANUAL")
    with Session(get_engine()) as s:
        assert s.scalar(select(CategorizacionAutomatica)) is None


def test_ingreso_no_se_categoriza(api):
    c = api.cuenta()
    m = api.mov("INGRESO", c["id"], 10, descripcion="Uber").json()["movimiento"]
    assert m["categoria_id"] is None and m["categoria_origen"] is None


def test_regla_con_monto_maximo(api):
    c = api.cuenta()
    api.post(
        "/reglas",
        {
            "nombre": "Kiosco chico",
            "categoria_id": api.categoria("Entretenimiento"),
            "condiciones": {"palabras": ["kiosco"], "monto_max": "500"},
        },
    )
    chico = api.mov("GASTO", c["id"], 200, descripcion="kiosco").json()["movimiento"]
    grande = api.mov("GASTO", c["id"], 900, descripcion="kiosco").json()["movimiento"]
    assert (chico["categoria_nombre"], chico["categoria_origen"]) == ("Entretenimiento", "REGLA")
    assert grande["categoria_origen"] != "REGLA"


def test_regla_coincidir_todas(api):
    c = api.cuenta()
    api.post(
        "/reglas",
        {
            "nombre": "Seguro del auto",
            "categoria_id": api.categoria("Transporte"),
            "condiciones": {"palabras": ["seguro", "auto"], "coincidir": "todas"},
        },
    )
    a = api.mov("GASTO", c["id"], 10, descripcion="seguro auto").json()["movimiento"]
    b = api.mov("GASTO", c["id"], 10, descripcion="seguro hogar").json()["movimiento"]
    assert a["categoria_origen"] == "REGLA"
    assert b["categoria_origen"] != "REGLA"


def test_regla_inactiva_no_aplica(api):
    c = api.cuenta()
    r = api.post(
        "/reglas",
        {
            "nombre": "X",
            "categoria_id": api.categoria("Salud"),
            "condiciones": {"palabras": ["uber"]},
        },
    ).json()["regla"]
    api.patch(f"/reglas/{r['id']}", {"activa": False})
    m = api.mov("GASTO", c["id"], 10, descripcion="uber").json()["movimiento"]
    assert m["categoria_origen"] == "MODELO"


# ------------------------------------------------------------------ CU-14 y precisión observada
def test_cambiar_descripcion_recategoriza_si_era_automatica(api):
    c = api.cuenta()
    m = api.mov("GASTO", c["id"], 10, descripcion="MERPAGO*UBER").json()["movimiento"]
    r = api.patch(f"/movimientos/{m['id']}", {"descripcion": "DEB AUT EDENOR"})
    assert r.json()["movimiento"]["categoria_nombre"] == "Servicios"


def test_cambiar_descripcion_no_toca_la_categoria_manual(api):
    c = api.cuenta()
    m = api.mov(
        "GASTO", c["id"], 10, descripcion="Uber", categoria_id=api.categoria("Salud")
    ).json()["movimiento"]
    r = api.patch(f"/movimientos/{m['id']}", {"descripcion": "DEB AUT EDENOR"})
    assert (
        r.json()["movimiento"]["categoria_nombre"],
        r.json()["movimiento"]["categoria_origen"],
    ) == (
        "Salud",
        "MANUAL",
    )


def test_corregir_a_mano_marca_la_sugerencia_y_queda_manual(api):
    c = api.cuenta()
    m = api.mov("GASTO", c["id"], 10, descripcion="MERPAGO*UBER").json()["movimiento"]
    r = api.patch(f"/movimientos/{m['id']}", {"categoria_id": api.categoria("Salud")})
    assert r.json()["movimiento"]["categoria_origen"] == "MANUAL"
    with Session(get_engine()) as s:
        assert s.scalar(select(CategorizacionAutomatica.corregida)) is True
    met = api.get("/categorizacion/metricas").json()["uso"]
    assert (met["sugerencias_evaluadas"], met["sugerencias_corregidas"]) == (1, 1)
    assert met["precision_observada"] == 0
    # Y el sistema aprende: el próximo gasto igual usa la corrección.
    m2 = api.mov("GASTO", c["id"], 10, descripcion="merpago uber").json()["movimiento"]
    assert (m2["categoria_nombre"], m2["categoria_origen"]) == ("Salud", "HISTORIAL")


def test_confirmar_la_categoria_automatica_la_vuelve_manual(api):
    c = api.cuenta()
    m = api.mov("GASTO", c["id"], 10, descripcion="MERPAGO*UBER").json()["movimiento"]
    r = api.patch(f"/movimientos/{m['id']}", {"categoria_id": m["categoria_id"]})
    assert r.status_code == 200
    assert r.json()["movimiento"]["categoria_origen"] == "MANUAL"
    met = api.get("/categorizacion/metricas").json()["uso"]
    assert met["precision_observada"] == 1


def test_pedir_categoria_automatica_en_la_edicion(api):
    c = api.cuenta()
    m = api.mov(
        "GASTO", c["id"], 10, descripcion="MERPAGO*UBER", categoria_id=api.categoria("Salud")
    ).json()["movimiento"]
    r = api.patch(f"/movimientos/{m['id']}", {"categoria_id": None})
    assert (
        r.json()["movimiento"]["categoria_nombre"],
        r.json()["movimiento"]["categoria_origen"],
    ) == (
        "Transporte",
        "MODELO",
    )


def test_pasar_de_ingreso_a_gasto_categoriza(api):
    c = api.cuenta()
    m = api.mov("INGRESO", c["id"], 10, descripcion="DEB AUT EDENOR").json()["movimiento"]
    r = api.patch(f"/movimientos/{m['id']}", {"tipo": "GASTO"})
    assert r.json()["movimiento"]["categoria_nombre"] == "Servicios"


# ------------------------------------------------------------------ recategorizar
def test_recategorizar_solo_toca_lo_no_manual(api):
    c = api.cuenta()
    manual = api.mov(
        "GASTO", c["id"], 10, descripcion="Pago del club", categoria_id=api.categoria("Salud")
    ).json()["movimiento"]
    auto = api.mov("GASTO", c["id"], 10, descripcion="DEB AUT NETFLIX").json()["movimiento"]
    # Simula un gasto viejo que había quedado en "Otros" (p. ej. importado antes de la Fase 4).
    with Session(get_engine()) as s:
        s.execute(
            update(Movimiento)
            .where(Movimiento.id == uuid.UUID(auto["id"]))
            .values(categoria_id=uuid.UUID(api.categoria("Otros")), categoria_origen="OTROS")
        )
        s.commit()
    r = api.post("/categorizacion/recategorizar")
    assert r.status_code == 200
    assert r.json()["mensaje"] == mensajes.RECATEGORIZADOS.format(1)
    assert api.get(f"/movimientos/{auto['id']}").json()["categoria_nombre"] == "Servicios"
    assert api.get(f"/movimientos/{manual['id']}").json()["categoria_nombre"] == "Salud"


# ------------------------------------------------------------------ reglas (CRUD)
def test_crud_de_reglas(api):
    cat = api.categoria("Transporte")
    r = api.post(
        "/reglas",
        {
            "nombre": "Apps de viaje",
            "categoria_id": cat,
            "prioridad": 50,
            "condiciones": {"palabras": [" uber ", "cabify", ""]},
        },
    )
    assert r.status_code == 201
    regla = r.json()["regla"]
    assert regla["condiciones"]["palabras"] == ["uber", "cabify"]
    assert regla["categoria_nombre"] == "Transporte"
    assert [x["id"] for x in api.get("/reglas").json()] == [regla["id"]]
    r = api.patch(f"/reglas/{regla['id']}", {"nombre": "Viajes", "prioridad": 200})
    assert (r.json()["regla"]["nombre"], r.json()["regla"]["prioridad"]) == ("Viajes", 200)
    assert api.delete(f"/reglas/{regla['id']}").status_code == 200
    assert api.get("/reglas").json() == []


@pytest.mark.parametrize(
    "datos",
    [
        {"nombre": "", "condiciones": {"palabras": ["a"]}},
        {"nombre": "X", "condiciones": {"palabras": []}},
        {"nombre": "X", "condiciones": {"palabras": ["a"], "coincidir": "ninguna"}},
        {"nombre": "X", "condiciones": {"palabras": ["a"], "monto_min": "10", "monto_max": "5"}},
        {"nombre": "X", "condiciones": {"palabras": ["a"], "monto_min": "abc"}},
        {"nombre": "X", "condiciones": {"palabras": ["a"]}, "prioridad": 5000},
    ],
)
def test_reglas_invalidas(api, datos):
    r = api.post("/reglas", {"categoria_id": api.categoria("Salud"), **datos})
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.REGLA_DATOS_INVALIDOS


def test_regla_con_categoria_inexistente(api):
    r = api.post(
        "/reglas",
        {"nombre": "X", "categoria_id": str(uuid.uuid4()), "condiciones": {"palabras": ["a"]}},
    )
    assert r.status_code == 422


def test_reglas_ajenas(api, otro):
    r = api.post(
        "/reglas",
        {
            "nombre": "Mía",
            "categoria_id": api.categoria("Salud"),
            "condiciones": {"palabras": ["uber"]},
        },
    ).json()["regla"]
    assert otro.get("/reglas").json() == []
    assert otro.patch(f"/reglas/{r['id']}", {"nombre": "X"}).status_code == 404
    assert otro.delete(f"/reglas/{r['id']}").status_code == 404
    # La regla de otro usuario no se aplica a mis gastos.
    c = otro.cuenta()
    m = otro.mov("GASTO", c["id"], 10, descripcion="uber").json()["movimiento"]
    assert m["categoria_origen"] == "MODELO"


# ------------------------------------------------------------------ sugerir, métricas, health
def test_sugerir_no_guarda_nada(api):
    r = api.post("/categorizacion/sugerir", {"descripcion": "DEB AUT EDENOR"})
    assert r.json()["categoria_nombre"] == "Servicios" and r.json()["metodo"] == "MODELO"
    assert api.get("/movimientos").json()["total"] == 0


def test_metricas(api):
    c = api.cuenta()
    api.mov("GASTO", c["id"], 10, descripcion="MERPAGO*UBER")
    api.mov("GASTO", c["id"], 10, descripcion="zzz")
    api.mov("GASTO", c["id"], 10, descripcion="x", categoria_id=api.categoria("Salud"))
    m = api.get("/categorizacion/metricas").json()
    assert m["modelo"]["estado"] == "ok" and m["modelo"]["precision_no_vistos"] >= 0.85
    assert m["uso"]["gastos"] == 3
    assert m["uso"]["por_origen"]["MODELO"] == 1
    assert m["uso"]["por_origen"]["OTROS"] == 1
    assert m["uso"]["por_origen"]["MANUAL"] == 1
    assert m["uso"]["automaticos"] == 1


def test_health_informa_el_modelo(client):
    assert client.get("/api/health").json()["nlp"] == "ok"


def test_sin_modelo_la_app_sigue_y_todo_va_a_otros(api, client, monkeypatch):
    monkeypatch.setattr(categorizacion, "get_modelo", lambda: None)
    c = api.cuenta()
    m = api.mov("GASTO", c["id"], 10, descripcion="MERPAGO*UBER").json()["movimiento"]
    assert (m["categoria_nombre"], m["categoria_origen"]) == ("Otros", "OTROS")
    assert client.get("/api/health").json()["nlp"] == "sin_modelo"


def test_importar_categoriza_las_filas_sin_categoria(api):
    c = api.cuenta()
    csv = "Fecha;Descripción;Monto\n05/11/2026;DEB AUT EDENOR;-100\n"
    api.client.post(
        "/api/movimientos/importar",
        files={"archivo": ("a.csv", csv.encode())},
        data={"cuenta_id": c["id"], "filas": "2"},
        headers=api.headers,
    )
    m = api.get("/movimientos").json()["items"][0]
    assert (m["categoria_nombre"], m["categoria_origen"]) == ("Servicios", "MODELO")


# ------------------------------------------------------------------ migración 0005
def test_migracion_completa_el_origen_de_los_gastos_existentes(api):
    c = api.cuenta()
    otros = api.mov("GASTO", c["id"], 10, descripcion="zzz").json()["movimiento"]
    manual = api.mov(
        "GASTO", c["id"], 10, descripcion="x", categoria_id=api.categoria("Salud")
    ).json()["movimiento"]
    cfg = alembic_config()
    command.downgrade(cfg, "0004")
    command.upgrade(cfg, "head")
    with get_engine().connect() as conn:
        origen = dict(conn.execute(text("SELECT id::text, categoria_origen FROM movimiento")).all())
    assert origen[otros["id"]] == "OTROS"
    assert origen[manual["id"]] == "MANUAL"
