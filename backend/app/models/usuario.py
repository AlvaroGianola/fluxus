"""Usuario (Tabla 1 del TP) con los agregados del ADR-0010."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Uuid, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.legal import TERMINOS_VERSION
from app.db import Base


class EstadoUsuario(StrEnum):
    PENDIENTE_VALIDACION = "PENDIENTE_VALIDACION"
    ACTIVO = "ACTIVO"
    INACTIVO = "INACTIVO"
    SUSPENDIDO = "SUSPENDIDO"
    ELIMINADO = "ELIMINADO"


class Rol(StrEnum):
    USUARIO = "USUARIO"
    DEMO = "DEMO"
    ADMIN = "ADMIN"  # Fase 9: administra usuarios (y usa las finanzas como cualquiera)


def _in(col: str, enum: type[StrEnum]) -> str:
    valores = ", ".join(f"'{v.value}'" for v in enum)
    return f"{col} IN ({valores})"


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (
        CheckConstraint(_in("estado", EstadoUsuario), name="estado_valido"),
        CheckConstraint(_in("rol", Rol), name="rol_valido"),
        CheckConstraint("email = lower(email)", name="email_minusculas"),
        CheckConstraint("intentos_fallidos >= 0", name="intentos_no_negativos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(
        String(20), default=EstadoUsuario.PENDIENTE_VALIDACION.value
    )
    ultimo_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    intentos_fallidos: Mapped[int] = mapped_column(Integer, default=0)
    # Agregados (ADR-0010)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rol: Mapped[str] = mapped_column(String(20), default=Rol.USUARIO.value)
    # Fase 5 (ADR-0015): recibir por correo las alertas ALTA y CRITICA.
    alertas_correo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Fase 8 (ADR-0018): bloqueo propio de la baja (CU-15 A2), separado del login.
    baja_intentos: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    baja_bloqueada_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Versión de términos y privacidad aceptada (NULL: cuenta anterior a la Fase 8).
    terminos_version: Mapped[str | None] = mapped_column(String(20))
    terminos_aceptados_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def terminos_pendientes(self) -> bool:
        """True si no aceptó la versión vigente de términos y privacidad (Fase 8)."""
        return self.terminos_version != TERMINOS_VERSION
