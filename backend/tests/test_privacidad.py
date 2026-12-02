"""Privacidad (Fase 8): términos versionados, exportación completa y purga de pendientes."""

import json
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mensajes
from app.core.legal import TERMINOS_VERSION
from app.db import get_engine
from app.models import Auditoria, EstadoUsuario, Usuario
from app.services import baja


# ---------------------------------------------------------------- términos
def test_registro_exige_aceptar_los_terminos(flujo):
    r = flujo.registrar(acepta_terminos=False)
    assert r.status_code == 422
    assert r.json()["mensaje"] == mensajes.TERMINOS_NO_ACEPTADOS
    with Session(get_engine()) as s:
        assert s.scalar(select(Usuario)) is None


def test_registro_guarda_la_version_aceptada(flujo, clock):
    assert flujo.registrar().status_code == 201
    with Session(get_engine()) as s:
        u = s.scalar(select(Usuario))
        assert u.terminos_version == TERMINOS_VERSION
        assert u.terminos_aceptados_en == clock.now()


def test_cuenta_anterior_tiene_que_aceptar_la_version_vigente(api):
    assert api.get("/me").json()["terminos_pendientes"] is False
    with Session(get_engine()) as s:
        s.execute(Usuario.__table__.update().values(terminos_version=None))
        s.commit()
    assert api.get("/me").json()["terminos_pendientes"] is True

    r = api.post("/me/terminos", {"version": "1999-01-01"})
    assert r.status_code == 409
    assert r.json()["mensaje"] == mensajes.TERMINOS_VERSION_INVALIDA

    r = api.post("/me/terminos", {"version": TERMINOS_VERSION})
    assert r.status_code == 200
    assert r.json()["usuario"]["terminos_pendientes"] is False
    with Session(get_engine()) as s:
        assert s.scalar(select(Auditoria).where(Auditoria.accion == "TERMINOS_ACEPTADOS"))


# ---------------------------------------------------------------- exportación
def test_exportacion_completa_sin_secretos(api, otro):
    cuenta = api.cuenta("Banco")
    api.mov("INGRESO", cuenta["id"], "100000", descripcion="Sueldo")
    api.mov("GASTO", cuenta["id"], "2500", descripcion="Farmacia")
    api.post(
        "/reglas",
        {
            "nombre": "Farmacia",
            "condiciones": {"palabras": ["farmacia"]},
            "categoria_id": api.categoria("Salud"),
        },
    )
    api.post(
        "/escenarios",
        {
            "nombre": "Viaje",
            "moneda": "ARS",
            "movimientos": [{"fecha": "2027-02-01", "monto": "1000"}],
        },
    )
    otro.mov("GASTO", otro.cuenta("De Beto")["id"], "99", descripcion="Ajeno")

    r = api.get("/me/exportar")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert "attachment" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store"
    datos = r.json()

    assert datos["formato"] == "fluxus-exportacion-1"
    assert datos["usuario"]["email"] == "ana@example.com"
    assert [c["alias"] for c in datos["cuentas"]] == ["Banco"]
    assert datos["cuentas"][0]["saldos"][0]["saldo"] == "97500.00"
    assert sorted(m["descripcion"] for m in datos["movimientos"]) == ["Farmacia", "Sueldo"]
    assert [x["nombre"] for x in datos["reglas_categorizacion"]] == ["Farmacia"]
    assert datos["escenarios"][0]["nombre"] == "Viaje"
    assert len(datos["escenarios"][0]["movimientos"]) == 1
    for clave in ("proyecciones", "alertas", "notificaciones", "categorias_propias"):
        assert isinstance(datos[clave], list)

    texto = json.dumps(datos)
    for prohibido in ("password", "hash", "token", "intentos", "bloque", "Ajeno", "De Beto"):
        assert prohibido not in texto
    with Session(get_engine()) as s:
        assert s.scalar(select(Auditoria).where(Auditoria.accion == "EXPORTACION_DATOS"))


def test_exportacion_requiere_sesion(client):
    assert client.get("/api/me/exportar").status_code == 401


# ---------------------------------------------------------------- purga
def test_purga_borra_solo_pendientes_viejas(flujo, clock):
    assert flujo.registrar("vieja@example.com").status_code == 201
    flujo.usuario_activo("activa@example.com")
    clock.advance(days=baja.DIAS_PURGA_PENDIENTES, seconds=1)
    assert flujo.registrar("nueva@example.com").status_code == 201

    with Session(get_engine()) as s:
        assert baja.purgar_pendientes(s, clock.now()) == 1
    with Session(get_engine()) as s:
        quedan = {u.email: u.estado for u in s.scalars(select(Usuario))}
        assert quedan == {
            "activa@example.com": EstadoUsuario.ACTIVO.value,
            "nueva@example.com": EstadoUsuario.PENDIENTE_VALIDACION.value,
        }
        purga = s.scalar(select(Auditoria).where(Auditoria.accion == "BAJA_USUARIO"))
        assert purga.detalle == {"motivo": "sin_activar"}
    # El correo queda libre.
    assert flujo.registrar("vieja@example.com").status_code == 201


def test_job_de_purga(flujo, clock, monkeypatch):
    from app.jobs import worker

    assert flujo.registrar("vieja@example.com").status_code == 201
    futuro = clock.now() + timedelta(days=8)
    monkeypatch.setattr(worker, "get_clock", lambda: type("C", (), {"now": lambda self: futuro})())
    assert worker.purgar_pendientes() == 1
    assert "purgar_pendientes" in {j.id for j in worker.build_scheduler().get_jobs()}


def test_usuario_inexistente_no_rompe_el_borrado():
    with Session(get_engine()) as s:
        from app.core.clock import get_clock

        baja.borrar_usuario(s, uuid.uuid4(), ahora=get_clock().now(), motivo="usuario")
        s.commit()
