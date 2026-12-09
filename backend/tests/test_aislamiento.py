"""Barrido de aislamiento entre usuarios (Fase 8, MVP multiusuario).

Recorre TODAS las rutas de la API que llevan un id en el path y las llama como Beto con
los ids de recursos de Ana: cada una tiene que responder 404 (403 las de administración)
sin tocar nada. Si se agrega una ruta con un parámetro nuevo, el test falla hasta que se
le dé un recurso de prueba.
"""

import uuid

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db import get_engine
from app.main import create_app
from app.models import Alerta, Movimiento, Notificacion

# Cuerpo mínimo válido para las rutas que lo exigen (así el 404 sale del chequeo de
# propiedad y no de la validación).
CUERPOS = {
    ("PATCH", "/api/cuentas/{cuenta_id}"): {"alias": "Robada"},
    ("PATCH", "/api/movimientos/{movimiento_id}"): {"descripcion": "Robado"},
    ("PATCH", "/api/reglas/{regla_id}"): {"nombre": "Robada"},
    ("PATCH", "/api/escenarios/{escenario_id}"): {"nombre": "Robado"},
}


@pytest.fixture
def recursos(api, clock) -> dict[str, str]:
    """Un recurso de Ana por cada parámetro de ruta que existe en la API."""
    usuario_id = uuid.UUID(api.get("/me").json()["id"])
    cuenta = api.cuenta("Caja de Ana")
    api.mov("INGRESO", cuenta["id"], "50000", descripcion="Sueldo")
    r = api.mov("GASTO", cuenta["id"], "1000", descripcion="Kiosco")
    assert r.status_code == 201, r.text
    movimiento = r.json()["movimiento"]
    r = api.post(
        "/reglas",
        {
            "nombre": "Kiosco es salud",
            "condiciones": {"palabras": ["kiosco"]},
            "categoria_id": api.categoria("Salud"),
        },
    )
    assert r.status_code == 201, r.text
    regla = r.json()["regla"]
    r = api.post(
        "/escenarios",
        {
            "nombre": "Viaje",
            "moneda": "ARS",
            "movimientos": [{"fecha": "2027-02-01", "monto": "1000"}],
        },
    )
    assert r.status_code == 201, r.text
    escenario = r.json()

    lote = uuid.uuid4()
    alerta_id, notificacion_id = uuid.uuid4(), uuid.uuid4()
    with Session(get_engine()) as s:
        # Un lote de importación: se marca el gasto como importado.
        s.execute(
            update(Movimiento)
            .where(Movimiento.id == uuid.UUID(movimiento["id"]))
            .values(referencia_externa=f"lote:{lote}")
        )
        s.add(
            Alerta(
                id=alerta_id,
                usuario_id=usuario_id,
                tipo="SALDO_BAJO",
                severidad="MEDIA",
                titulo="Saldo bajo",
                mensaje="Prueba",
                fecha_creacion=clock.now(),
                estado="ACTIVA",
                clave="prueba",
            )
        )
        s.add(
            Notificacion(
                id=notificacion_id,
                usuario_id=usuario_id,
                tipo="ALERTA",
                titulo="Saldo bajo",
                mensaje="Prueba",
                fecha_creacion=clock.now(),
                leida=False,
            )
        )
        s.commit()

    return {
        "cuenta_id": cuenta["id"],
        "movimiento_id": movimiento["id"],
        "regla_id": regla["id"],
        "escenario_id": escenario["id"],
        "alerta_id": str(alerta_id),
        "notificacion_id": str(notificacion_id),
        "lote": str(lote),
        # Fase 9: rutas de administración; a un usuario común le tienen que dar 403.
        "usuario_id": str(api.get("/me").json()["id"]),
    }


def _rutas_con_id() -> list[tuple[str, str]]:
    """Desde el esquema OpenAPI: incluye las rutas de todos los routers anidados."""
    rutas = []
    for path, operaciones in create_app().openapi()["paths"].items():
        if "{" in path:
            rutas.extend((m.upper(), path) for m in sorted(operaciones))
    return rutas


def test_hay_rutas_para_barrer():
    assert len(_rutas_con_id()) >= 15


def test_ningun_endpoint_expone_recursos_de_otro_usuario(api, otro, recursos):
    rutas = _rutas_con_id()
    sin_recurso = []
    fugas = []
    for metodo, path in rutas:
        params = [p.split("}")[0] for p in path.split("{")[1:]]
        if any(p not in recursos for p in params):
            sin_recurso.append(f"{metodo} {path}")
            continue
        url = path
        for p in params:
            url = url.replace(f"{{{p}}}", recursos[p])
        cuerpo = CUERPOS.get((metodo, path))
        r = otro.client.request(metodo, url, headers=otro.headers, json=cuerpo)
        esperado = 403 if path.startswith("/api/admin/") else 404
        if r.status_code != esperado:
            fugas.append(f"{metodo} {path} → {r.status_code}")

    assert sin_recurso == [], "rutas nuevas sin recurso de prueba en el barrido"
    assert fugas == []

    # Y a Ana no le tocaron nada.
    assert api.get(f"/movimientos/{recursos['movimiento_id']}").json()["descripcion"] == "Kiosco"
    assert api.get(f"/escenarios/{recursos['escenario_id']}").json()["nombre"] == "Viaje"
    cuentas = api.get("/cuentas").json()
    assert [c["alias"] for c in cuentas] == ["Caja de Ana"]
    alertas = api.get("/alertas").json()
    assert any(
        a["id"] == recursos["alerta_id"] and a["estado"] == "ACTIVA" for a in alertas["items"]
    )
