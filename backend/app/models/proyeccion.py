"""Proyección (Fase 5, CU-09) y alertas (CU-06).

- `modelo_predictivo` es la Tabla 8: registro versionado de los modelos (H0009).
- `proyeccion_mensual` es la Tabla 10, por moneda y con intervalo; absorbe la Tabla 9
  (ResultadoPrediccion): cada fila ya es el resultado de una predicción (ADR-0015).
- `alerta` y `notificacion` son las Tablas 13 y 14.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.finanzas import DINERO, MONEDAS, _in


class TipoModelo(StrEnum):
    REGRESION_LINEAL = "REGRESION_LINEAL"
    ARIMA = "ARIMA"
    PROPHET = "PROPHET"
    OTRO = "OTRO"


class TipoAlerta(StrEnum):
    QUIEBRE_CAJA = "QUIEBRE_CAJA"
    SALDO_BAJO = "SALDO_BAJO"
    GASTO_ALTO = "GASTO_ALTO"
    SUSCRIPCION = "SUSCRIPCION"
    OTRA = "OTRA"


class Severidad(StrEnum):
    INFO = "INFO"
    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"
    CRITICA = "CRITICA"


class EstadoAlerta(StrEnum):
    ACTIVA = "ACTIVA"  # vigente y sin leer
    LEIDA = "LEIDA"  # vigente, el usuario ya la vio
    RESUELTA = "RESUELTA"  # la condición dejó de cumplirse


class ModeloPredictivo(Base):
    __tablename__ = "modelo_predictivo"
    __table_args__ = (
        CheckConstraint(_in("tipo_modelo", TipoModelo), name="tipo_modelo_valido"),
        CheckConstraint("estado IN ('ACTIVO', 'INACTIVO')", name="estado_valido"),
        UniqueConstraint("nombre", "version", name="uq_modelo_predictivo_nombre_version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(100))
    tipo_modelo: Mapped[str] = mapped_column(String(50))
    version: Mapped[str] = mapped_column(String(20))
    algoritmo: Mapped[str] = mapped_column(String(100))
    fecha_entrenamiento: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    metricas: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    estado: Mapped[str] = mapped_column(String(20), default="ACTIVO")


class ProyeccionMensual(Base):
    __tablename__ = "proyeccion_mensual"
    __table_args__ = (
        CheckConstraint(_in("moneda", MONEDAS), name="moneda_valida"),
        CheckConstraint("mes ~ '^[0-9]{4}-[0-9]{2}$'", name="mes_valido"),
        UniqueConstraint("usuario_id", "moneda", "mes", name="uq_proyeccion_usuario_moneda_mes"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )
    moneda: Mapped[str] = mapped_column(String(10))
    mes: Mapped[str] = mapped_column(String(7))
    saldo_inicial_proyectado: Mapped[Decimal] = mapped_column(DINERO)
    saldo_final_proyectado: Mapped[Decimal] = mapped_column(DINERO)
    intervalo_inferior: Mapped[Decimal | None] = mapped_column(DINERO)
    intervalo_superior: Mapped[Decimal | None] = mapped_column(DINERO)
    confianza: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    modelo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("modelo_predictivo.id", ondelete="RESTRICT")
    )
    modelo_utilizado: Mapped[str] = mapped_column(String(100))
    meses_historial: Mapped[int] = mapped_column(Integer)
    parcial: Mapped[bool] = mapped_column(Boolean)
    fecha_generacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Alerta(Base):
    __tablename__ = "alerta"
    __table_args__ = (
        CheckConstraint(_in("tipo", TipoAlerta), name="tipo_valido"),
        CheckConstraint(_in("severidad", Severidad), name="severidad_valida"),
        CheckConstraint(_in("estado", EstadoAlerta), name="estado_valido"),
        # Una sola alerta vigente por condición (deduplicación).
        Index(
            "ux_alerta_vigente",
            "usuario_id",
            "clave",
            unique=True,
            postgresql_where=text("estado <> 'RESUELTA'"),
        ),
        Index("ix_alerta_usuario_fecha", "usuario_id", "fecha_creacion"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(50))
    severidad: Mapped[str] = mapped_column(String(20))
    titulo: Mapped[str] = mapped_column(String(150))
    mensaje: Mapped[str] = mapped_column(Text)
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_lectura: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(20), default=EstadoAlerta.ACTIVA.value)
    # Agregados (ADR-0015)
    clave: Mapped[str] = mapped_column(String(200))
    moneda: Mapped[str | None] = mapped_column(String(10))
    datos: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    fecha_resolucion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notificacion(Base):
    __tablename__ = "notificacion"
    __table_args__ = (Index("ix_notificacion_usuario_fecha", "usuario_id", "fecha_creacion"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(50))
    titulo: Mapped[str] = mapped_column(String(150))
    mensaje: Mapped[str] = mapped_column(Text)
    # {"alerta_id": ..., "severidad": ..., "correo": "ENVIADO" | "FALLIDO" | "NO_CORRESPONDE"
    #  | "DESACTIVADO"}: registro de ambos canales (H0013).
    data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    leida: Mapped[bool] = mapped_column(Boolean, default=False)
