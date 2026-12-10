"""Auditoría (Tabla 15). Al borrar un usuario, usuario_id queda en NULL (D8)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class BajaReciente(Base):
    """Ids de cuentas eliminadas hace poco (Fase 10, ADR-0020).

    Es un UUID al azar sin ningún dato de la persona. Sirve para volver a borrar la cuenta si
    se restaura un backup anterior a la baja. Se purga cuando ya no queda ningún backup.
    """

    __tablename__ = "baja_reciente"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Auditoria(Base):
    __tablename__ = "auditoria"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="SET NULL"), index=True
    )
    accion: Mapped[str] = mapped_column(String(100))
    entidad: Mapped[str] = mapped_column(String(100))
    entidad_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ip: Mapped[str | None] = mapped_column(String(45))
    detalle: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
