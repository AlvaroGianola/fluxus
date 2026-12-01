"""Registro de auditoría sin datos sensibles (Tabla 15).

`detalle` pasa por una lista blanca: cualquier clave no prevista se descarta, así nunca
terminan en la tabla contraseñas, códigos, tokens ni correos.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import Auditoria

CLAVES_PERMITIDAS = frozenset(
    {"motivo", "intentos", "rol", "estado", "familia", "reenvio", "cantidad"}
)


def sanitizar(detalle: dict[str, Any] | None) -> dict[str, Any] | None:
    if not detalle:
        return None
    limpio = {
        k: v
        for k, v in detalle.items()
        if k in CLAVES_PERMITIDAS and isinstance(v, str | int | bool | None)
    }
    return limpio or None


def auditar(
    session: Session,
    *,
    accion: str,
    entidad: str,
    ahora: datetime,
    usuario_id: uuid.UUID | None = None,
    entidad_id: uuid.UUID | None = None,
    ip: str | None = None,
    detalle: dict[str, Any] | None = None,
) -> None:
    """Agrega el registro a la sesión; lo persiste el commit de quien llama."""
    session.add(
        Auditoria(
            usuario_id=usuario_id,
            accion=accion,
            entidad=entidad,
            entidad_id=entidad_id,
            fecha=ahora,
            ip=(ip or None) and ip[:45],
            detalle=sanitizar(detalle),
        )
    )
