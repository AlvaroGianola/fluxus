"""Tablas auxiliares de identidad (ADR-0010). Solo se guardan hashes, nunca valores."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.usuario import Usuario


class PropositoToken(StrEnum):
    ACTIVACION = "ACTIVACION"  # CU-12: vence a las 24 h
    RECUPERACION = "RECUPERACION"  # CU-16 (agregado): vence a los 30 min


class TokenVerificacion(Base):
    """Enlace enviado por correo (activación o recuperación de contraseña). Un solo uso."""

    __tablename__ = "token_verificacion"
    __table_args__ = (
        CheckConstraint("proposito IN ('ACTIVACION', 'RECUPERACION')", name="proposito_valido"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    proposito: Mapped[str] = mapped_column(
        String(20), default=PropositoToken.ACTIVACION.value, server_default="ACTIVACION"
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expira: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    usuario: Mapped[Usuario] = relationship()


class PropositoOtp(StrEnum):
    LOGIN = "LOGIN"  # CU-13
    BAJA = "BAJA"  # CU-15: confirmar la eliminación de la cuenta


class CodigoOtp(Base):
    """Código de 6 dígitos por correo. El id es el `desafio_id` que ve el cliente.

    Si el código vence (CU-13 A3 / CU-15 A4) se regenera en la misma fila.
    """

    __tablename__ = "codigo_otp"
    __table_args__ = (CheckConstraint("proposito IN ('LOGIN', 'BAJA')", name="proposito_valido"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    proposito: Mapped[str] = mapped_column(
        String(10), default=PropositoOtp.LOGIN.value, server_default="LOGIN"
    )
    intentos: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )
    codigo_hash: Mapped[str] = mapped_column(String(64))
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expira: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reenvios: Mapped[int] = mapped_column(Integer, default=0)

    usuario: Mapped[Usuario] = relationship()


class SesionRefresh(Base):
    """Refresh token rotativo. Todos los de una misma sesión comparten `familia`."""

    __tablename__ = "sesion_refresh"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )
    familia: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expira: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revocado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Fase 9: rotado (con ventana de gracia) vs. revocado por logout o seguridad (sin gracia)
    rotado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    usuario: Mapped[Usuario] = relationship()
