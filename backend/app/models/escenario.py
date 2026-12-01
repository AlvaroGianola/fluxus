"""Simulador what-if (Fase 6, CU-07): Tablas 11 (EscenarioSimulacion) y 12
(EscenarioMovimiento).

Un escenario nunca toca los movimientos ni los saldos reales (H0014). Agrega a la Tabla 11
`moneda`, `fecha_ejecucion` y `resultado` (foto del último cálculo, para el listado) y a la
Tabla 12 `categoria_id` (el prototipo pide categoría). Ver ADR-0016.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.finanzas import DINERO, MONEDAS, _in


class EstadoEscenario(StrEnum):
    BORRADOR = "BORRADOR"  # creado o modificado, sin calcular
    EJECUTADO = "EJECUTADO"  # simulado al menos una vez
    ARCHIVADO = "ARCHIVADO"
    ELIMINADO = "ELIMINADO"  # borrado lógico


class TipoMovimientoSimulado(StrEnum):
    EGRESO = "EGRESO"
    INGRESO = "INGRESO"


class EscenarioSimulacion(Base):
    __tablename__ = "escenario_simulacion"
    __table_args__ = (
        CheckConstraint(_in("estado", EstadoEscenario), name="estado_valido"),
        CheckConstraint(_in("moneda", MONEDAS), name="moneda_valida"),
        Index("ix_escenario_usuario_estado", "usuario_id", "estado"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuario.id", ondelete="CASCADE"))
    nombre: Mapped[str] = mapped_column(String(100))
    descripcion: Mapped[str | None] = mapped_column(Text)
    moneda: Mapped[str] = mapped_column(String(10))
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(20), default=EstadoEscenario.BORRADOR.value)
    fecha_ejecucion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resultado: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    movimientos: Mapped[list["EscenarioMovimiento"]] = relationship(
        back_populates="escenario",
        cascade="all, delete-orphan",
        order_by="(EscenarioMovimiento.fecha, EscenarioMovimiento.id)",
        lazy="selectin",
    )


class EscenarioMovimiento(Base):
    __tablename__ = "escenario_movimiento"
    __table_args__ = (
        CheckConstraint(_in("tipo", TipoMovimientoSimulado), name="tipo_valido"),
        CheckConstraint("monto > 0", name="monto_positivo"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    escenario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("escenario_simulacion.id", ondelete="CASCADE"), index=True
    )
    fecha: Mapped[date] = mapped_column(Date)
    descripcion: Mapped[str | None] = mapped_column(String(255))
    monto: Mapped[Decimal] = mapped_column(DINERO)
    tipo: Mapped[str] = mapped_column(String(20))
    es_modificacion: Mapped[bool] = mapped_column(Boolean, default=False)
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categoria.id", ondelete="SET NULL")
    )

    escenario: Mapped[EscenarioSimulacion] = relationship(back_populates="movimientos")
