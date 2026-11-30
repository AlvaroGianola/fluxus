"""Cuentas, saldos, categorías y movimientos (Fase 3).

- `cuenta` es la Tabla 2 (CuentaUsuario) sin `saldo_actual`: el saldo vive en
  `saldo_cuenta`, una fila por cuenta y moneda (CU-04: balances por moneda).
- `movimiento` unifica las Tablas 3 y 4 (Transacción + Movimiento, decisión D4).
"""

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

MONEDAS = ("ARS", "USD", "EUR")
DINERO = Numeric(18, 2)


class TipoCuenta(StrEnum):
    CAJA_AHORRO = "CAJA_AHORRO"
    CUENTA_CORRIENTE = "CUENTA_CORRIENTE"
    TARJETA_CREDITO = "TARJETA_CREDITO"
    TARJETA_DEBITO = "TARJETA_DEBITO"
    OTRA = "OTRA"


class TipoMovimiento(StrEnum):
    INGRESO = "INGRESO"
    GASTO = "GASTO"
    AJUSTE = "AJUSTE"  # saldo inicial / correcciones; puede ser negativo


class OrigenMovimiento(StrEnum):
    MANUAL = "MANUAL"
    BANCO = "BANCO"
    TARJETA = "TARJETA"
    OTRO = "OTRO"


class EstadoMovimiento(StrEnum):
    PENDIENTE = "PENDIENTE"
    PROCESADA = "PROCESADA"
    CATEGORIZADA = "CATEGORIZADA"
    IGNORADA = "IGNORADA"


def _in(col: str, valores: tuple[str, ...] | type[StrEnum]) -> str:
    vals = [v.value for v in valores] if isinstance(valores, type) else list(valores)
    return f"{col} IN ({', '.join(repr(v) for v in vals)})"


class Categoria(Base):
    """Tabla 5. Las del sistema tienen usuario_id NULL; las propias, el del usuario."""

    __tablename__ = "categoria"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    nombre: Mapped[str] = mapped_column(String(100))
    descripcion: Mapped[str | None] = mapped_column(String(255))
    icono: Mapped[str | None] = mapped_column(String(100))
    color: Mapped[str | None] = mapped_column(String(20))
    categoria_padre_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categoria.id", ondelete="SET NULL")
    )
    es_sistema: Mapped[bool] = mapped_column(Boolean, default=False)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )


class Cuenta(Base):
    __tablename__ = "cuenta"
    __table_args__ = (
        CheckConstraint(_in("tipo", TipoCuenta), name="tipo_valido"),
        CheckConstraint(_in("moneda", MONEDAS), name="moneda_valida"),
        # Destino de la FK compuesta de movimiento (impide cruzar usuarios).
        UniqueConstraint("id", "usuario_id", name="uq_cuenta_id_usuario"),
        # Una sola cuenta principal por usuario.
        Index(
            "ux_cuenta_principal",
            "usuario_id",
            unique=True,
            postgresql_where=text("es_principal"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(100))
    tipo: Mapped[str] = mapped_column(String(30))
    moneda: Mapped[str] = mapped_column(String(10))
    es_principal: Mapped[bool] = mapped_column(Boolean, default=False)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    saldos: Mapped[list["SaldoCuenta"]] = relationship(
        order_by="SaldoCuenta.moneda", lazy="selectin", passive_deletes=True
    )


class SaldoCuenta(Base):
    __tablename__ = "saldo_cuenta"
    __table_args__ = (CheckConstraint(_in("moneda", MONEDAS), name="moneda_valida"),)

    cuenta_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cuenta.id", ondelete="CASCADE"), primary_key=True
    )
    moneda: Mapped[str] = mapped_column(String(10), primary_key=True)
    saldo: Mapped[Decimal] = mapped_column(DINERO, default=Decimal("0"))


class Movimiento(Base):
    __tablename__ = "movimiento"
    __table_args__ = (
        ForeignKeyConstraint(
            ["cuenta_id", "usuario_id"],
            ["cuenta.id", "cuenta.usuario_id"],
            name="fk_movimiento_cuenta_usuario",
            ondelete="CASCADE",
        ),
        CheckConstraint(_in("tipo", TipoMovimiento), name="tipo_valido"),
        CheckConstraint(_in("moneda", MONEDAS), name="moneda_valida"),
        CheckConstraint(_in("origen", OrigenMovimiento), name="origen_valido"),
        CheckConstraint(_in("estado", EstadoMovimiento), name="estado_valido"),
        CheckConstraint("monto > 0 OR (tipo = 'AJUSTE' AND monto <> 0)", name="monto_valido"),
        Index("ix_movimiento_usuario_fecha", "usuario_id", "fecha"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    cuenta_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categoria.id", ondelete="SET NULL"), index=True
    )
    tipo: Mapped[str] = mapped_column(String(20))
    monto: Mapped[Decimal] = mapped_column(DINERO)
    moneda: Mapped[str] = mapped_column(String(10))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    descripcion: Mapped[str | None] = mapped_column(String(255))
    origen: Mapped[str] = mapped_column(String(30), default=OrigenMovimiento.MANUAL.value)
    estado: Mapped[str] = mapped_column(String(20))
    referencia_externa: Mapped[str | None] = mapped_column(String(150))
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    cuenta: Mapped[Cuenta] = relationship(foreign_keys=[cuenta_id], viewonly=True)
    categoria: Mapped[Categoria | None] = relationship(viewonly=True)
