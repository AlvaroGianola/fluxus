"""Exportación completa de los datos del usuario (Fase 8, derecho de acceso de la Ley 25.326).

Devuelve un JSON con todo lo que la base guarda del usuario, salvo secretos (hash de la
contraseña, códigos, tokens y sesiones) y los campos internos de control de acceso.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Alerta,
    Categoria,
    CategorizacionAutomatica,
    Cuenta,
    EscenarioSimulacion,
    Movimiento,
    Notificacion,
    ProyeccionMensual,
    ReglaCategorizacion,
    SaldoCuenta,
    Usuario,
)

FORMATO = "fluxus-exportacion-1"
CAMPOS_USUARIO = (
    "id",
    "nombre",
    "email",
    "fecha_registro",
    "estado",
    "rol",
    "ultimo_login",
    "alertas_correo",
    "terminos_version",
    "terminos_aceptados_en",
)


def _valor(v: Any) -> Any:
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, datetime | date):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    return v


def _fila(obj: Any, excluir: tuple[str, ...] = ("usuario_id",)) -> dict[str, Any]:
    return {
        c.key: _valor(getattr(obj, c.key))
        for c in obj.__mapper__.column_attrs
        if c.key not in excluir
    }


def exportar(session: Session, usuario: Usuario, ahora: datetime) -> dict[str, Any]:
    uid = usuario.id
    cuentas = list(
        session.scalars(select(Cuenta).where(Cuenta.usuario_id == uid).order_by(Cuenta.creado))
    )
    ids_cuentas = [c.id for c in cuentas]
    saldos = (
        list(session.scalars(select(SaldoCuenta).where(SaldoCuenta.cuenta_id.in_(ids_cuentas))))
        if ids_cuentas
        else []
    )
    movimientos = list(
        session.scalars(
            select(Movimiento)
            .where(Movimiento.usuario_id == uid)
            .order_by(Movimiento.fecha, Movimiento.id)
        )
    )
    ids_movs = [m.id for m in movimientos]
    sugerencias = (
        list(
            session.scalars(
                select(CategorizacionAutomatica).where(
                    CategorizacionAutomatica.movimiento_id.in_(ids_movs)
                )
            )
        )
        if ids_movs
        else []
    )
    escenarios = list(
        session.scalars(
            select(EscenarioSimulacion)
            .where(EscenarioSimulacion.usuario_id == uid)
            .order_by(EscenarioSimulacion.fecha_creacion)
        )
    )

    def todos(modelo: Any, orden: Any) -> list[dict[str, Any]]:
        filas = session.scalars(select(modelo).where(modelo.usuario_id == uid).order_by(orden))
        return [_fila(f) for f in filas]

    return {
        "formato": FORMATO,
        "exportado_en": ahora.isoformat(),
        "usuario": {k: _valor(getattr(usuario, k)) for k in CAMPOS_USUARIO},
        "cuentas": [
            {
                **_fila(c),
                "saldos": [_fila(s, ("cuenta_id",)) for s in saldos if s.cuenta_id == c.id],
            }
            for c in cuentas
        ],
        "categorias_propias": todos(Categoria, Categoria.nombre),
        "movimientos": [_fila(m) for m in movimientos],
        "categorizaciones_automaticas": [_fila(s) for s in sugerencias],
        "reglas_categorizacion": todos(ReglaCategorizacion, ReglaCategorizacion.creado),
        "escenarios": [
            {
                **_fila(e),
                "movimientos": [_fila(m, ("escenario_id",)) for m in e.movimientos],
            }
            for e in escenarios
        ],
        "proyecciones": todos(ProyeccionMensual, ProyeccionMensual.mes),
        "alertas": todos(Alerta, Alerta.fecha_creacion),
        "notificaciones": todos(Notificacion, Notificacion.fecha_creacion),
    }
