"""Administración de usuarios (Fase 9, ADR-0019).

El administrador ve métricas agregadas y datos de cuenta (email, estado, fechas y
cantidades), nunca montos, descripciones ni ningún otro dato financiero. Puede suspender
y reactivar cuentas; todo queda auditado.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import mensajes
from app.core.errors import AppError
from app.email import plantillas
from app.email.mailer import Mailer, MailerError
from app.models import (
    Cuenta,
    EscenarioSimulacion,
    EstadoEscenario,
    EstadoUsuario,
    Movimiento,
    ReglaCategorizacion,
    Rol,
    Usuario,
)
from app.services.auditoria import auditar
from app.services.auth import _revocar_todas_las_sesiones
from app.services.cuotas import RECURSOS

log = logging.getLogger(__name__)

UMBRAL_CUOTA = 0.8  # "cerca del límite": 80 % o más de alguna cuota


def _por_usuario(session: Session, modelo: Any, *condiciones: Any) -> dict[uuid.UUID, int]:
    q = select(modelo.usuario_id, func.count()).group_by(modelo.usuario_id)
    for c in condiciones:
        q = q.where(c)
    return {uid: n for uid, n in session.execute(q)}


def _conteos(session: Session) -> dict[str, dict[uuid.UUID, int]]:
    return {
        "cuentas": _por_usuario(session, Cuenta),
        "movimientos": _por_usuario(session, Movimiento),
        "reglas": _por_usuario(session, ReglaCategorizacion),
        "escenarios": _por_usuario(
            session,
            EscenarioSimulacion,
            EscenarioSimulacion.estado != EstadoEscenario.ELIMINADO.value,
        ),
    }


def metricas(session: Session, ahora: datetime) -> dict[str, Any]:
    s = get_settings()
    por_estado = {e.value: 0 for e in EstadoUsuario}
    for estado, n in session.execute(select(Usuario.estado, func.count()).group_by(Usuario.estado)):
        por_estado[estado] = n

    def contar(condicion: Any) -> int:
        return session.scalar(select(func.count()).select_from(Usuario).where(condicion)) or 0

    conteos = _conteos(session)
    cerca: set[uuid.UUID] = set()
    for recurso, por_usuario in conteos.items():
        limite = RECURSOS[recurso].limite(s)
        cerca |= {uid for uid, n in por_usuario.items() if n >= UMBRAL_CUOTA * limite}

    return {
        "usuarios": {
            "total": sum(por_estado.values()),
            "por_estado": por_estado,
            "registros_7d": contar(Usuario.fecha_registro >= ahora - timedelta(days=7)),
            "registros_30d": contar(Usuario.fecha_registro >= ahora - timedelta(days=30)),
            "activos_7d": contar(Usuario.ultimo_login >= ahora - timedelta(days=7)),
            "activos_30d": contar(Usuario.ultimo_login >= ahora - timedelta(days=30)),
            "cerca_de_cuota": len(cerca),
        },
        "totales": {k: sum(v.values()) for k, v in conteos.items()},
        "cuotas": {k: r.limite(s) for k, r in RECURSOS.items()},
        "base_bytes": session.scalar(text("SELECT pg_database_size(current_database())")),
        "registro_abierto": s.registro_abierto,
    }


@dataclass(frozen=True)
class PaginaUsuarios:
    items: list[dict[str, Any]]
    total: int


def listar(
    session: Session, *, q: str | None, estado: str | None, limite: int, desplazamiento: int
) -> PaginaUsuarios:
    consulta = select(Usuario)
    if q:
        patron = f"%{q.strip().lower()}%"
        consulta = consulta.where(
            or_(Usuario.email.like(patron), func.lower(Usuario.nombre).like(patron))
        )
    if estado:
        consulta = consulta.where(Usuario.estado == estado)
    total = session.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    usuarios = list(
        session.scalars(
            consulta.order_by(Usuario.fecha_registro.desc(), Usuario.id)
            .limit(limite)
            .offset(desplazamiento)
        )
    )
    conteos = _conteos(session)
    items = [
        {
            "id": u.id,
            "nombre": u.nombre,
            "email": u.email,
            "rol": u.rol,
            "estado": u.estado,
            "fecha_registro": u.fecha_registro,
            "ultimo_login": u.ultimo_login,
            **{k: conteos[k].get(u.id, 0) for k in conteos},
        }
        for u in usuarios
    ]
    return PaginaUsuarios(items, total)


def _usuario(session: Session, usuario_id: uuid.UUID) -> Usuario:
    u = session.get(Usuario, usuario_id)
    if u is None:
        raise AppError(404, "USUARIO_NO_ENCONTRADO", mensajes.ADMIN_USUARIO_NO_ENCONTRADO)
    return u


def _avisar(mailer: Mailer, u: Usuario, correo: tuple[str, str]) -> None:
    try:
        mailer.enviar(u.email, *correo)
    except MailerError:
        log.warning("administración: no salió el correo de aviso al usuario")


def suspender(
    session: Session,
    *,
    admin: Usuario,
    usuario_id: uuid.UUID,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> Usuario:
    u = _usuario(session, usuario_id)
    if u.id == admin.id or u.rol == Rol.ADMIN.value:
        raise AppError(409, "NO_SUSPENDIBLE", mensajes.ADMIN_NO_SUSPENDIBLE)
    if u.estado != EstadoUsuario.ACTIVO.value:
        raise AppError(409, "ESTADO_INVALIDO", mensajes.ADMIN_ESTADO_INVALIDO)
    u.estado = EstadoUsuario.SUSPENDIDO.value
    _revocar_todas_las_sesiones(session, u.id, ahora, excepto_familia=None)
    auditar(
        session,
        accion="USUARIO_SUSPENDIDO",
        entidad="usuario",
        entidad_id=u.id,
        usuario_id=admin.id,
        ahora=ahora,
        ip=ip,
        detalle={"estado": u.estado},
    )
    session.commit()
    _avisar(mailer, u, plantillas.cuenta_suspendida(u.nombre))
    return u


def reactivar(
    session: Session,
    *,
    admin: Usuario,
    usuario_id: uuid.UUID,
    ahora: datetime,
    mailer: Mailer,
    ip: str | None,
) -> Usuario:
    u = _usuario(session, usuario_id)
    if u.estado != EstadoUsuario.SUSPENDIDO.value:
        raise AppError(409, "ESTADO_INVALIDO", mensajes.ADMIN_ESTADO_INVALIDO)
    u.estado = EstadoUsuario.ACTIVO.value
    auditar(
        session,
        accion="USUARIO_REACTIVADO",
        entidad="usuario",
        entidad_id=u.id,
        usuario_id=admin.id,
        ahora=ahora,
        ip=ip,
        detalle={"estado": u.estado},
    )
    session.commit()
    _avisar(mailer, u, plantillas.cuenta_reactivada(u.nombre))
    return u
