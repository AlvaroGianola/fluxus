"""Cuotas por usuario (Fase 9, ADR-0019): protegen el disco de un servidor compartido.

Son "blandas": se cuenta y después se inserta, así que dos pedidos simultáneos pueden
pasarse por uno. Para el objetivo (que nadie llene la base) alcanza.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core import mensajes
from app.core.errors import AppError
from app.models import Cuenta, EscenarioSimulacion, EstadoEscenario, Movimiento, ReglaCategorizacion


@dataclass(frozen=True)
class Recurso:
    nombre: str  # en plural, para el mensaje
    limite: Callable[[Settings], int]
    contar: Callable[[Session, uuid.UUID], int]


def _contar(modelo, *condiciones):  # type: ignore[no-untyped-def]
    def contar(session: Session, usuario_id: uuid.UUID) -> int:
        q = select(func.count()).select_from(modelo).where(modelo.usuario_id == usuario_id)
        for c in condiciones:
            q = q.where(c)
        return session.scalar(q) or 0

    return contar


RECURSOS: dict[str, Recurso] = {
    "cuentas": Recurso("cuentas", lambda s: s.cuota_cuentas, _contar(Cuenta)),
    "movimientos": Recurso("movimientos", lambda s: s.cuota_movimientos, _contar(Movimiento)),
    "reglas": Recurso(
        "reglas de categorización", lambda s: s.cuota_reglas, _contar(ReglaCategorizacion)
    ),
    "escenarios": Recurso(
        "escenarios",
        lambda s: s.cuota_escenarios,
        _contar(EscenarioSimulacion, EscenarioSimulacion.estado != EstadoEscenario.ELIMINADO.value),
    ),
}


def uso(session: Session, usuario_id: uuid.UUID) -> dict[str, tuple[int, int]]:
    """{recurso: (usados, límite)} del usuario."""
    s = get_settings()
    return {k: (r.contar(session, usuario_id), r.limite(s)) for k, r in RECURSOS.items()}


def verificar(session: Session, usuario_id: uuid.UUID, recurso: str, nuevos: int = 1) -> None:
    """Lanza 409 CUOTA_EXCEDIDA si agregar `nuevos` supera el límite del usuario."""
    r = RECURSOS[recurso]
    limite = r.limite(get_settings())
    if r.contar(session, usuario_id) + nuevos > limite:
        raise AppError(
            409,
            "CUOTA_EXCEDIDA",
            mensajes.CUOTA_EXCEDIDA.format(limite=f"{limite:,}".replace(",", "."), nombre=r.nombre),
            recurso=recurso,
            limite=limite,
        )
