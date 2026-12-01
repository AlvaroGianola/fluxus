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
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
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


class OrigenCategoria(StrEnum):
    """Cómo se decidió la categoría de un gasto (CU-05)."""

    MANUAL = "MANUAL"  # la eligió el usuario (o venía en el archivo importado)
    REGLA = "REGLA"  # regla del usuario (Tabla 6)
    HISTORIAL = "HISTORIAL"  # el usuario ya había categorizado un gasto igual
    MODELO = "MODELO"  # modelo NLP con confianza suficiente
    OTROS = "OTROS"  # no se pudo identificar (CU-05 A1)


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
        CheckConstraint(
            "categoria_origen IS NULL OR " + _in("categoria_origen", OrigenCategoria),
            name="categoria_origen_valido",
        ),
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
    # CU-05: cómo se decidió la categoría y con qué confianza (solo gastos).
    categoria_origen: Mapped[str | None] = mapped_column(String(20))
    categoria_confianza: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actualizado: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    cuenta: Mapped[Cuenta] = relationship(foreign_keys=[cuenta_id], viewonly=True)
    categoria: Mapped[Categoria | None] = relationship(viewonly=True)


class ReglaCategorizacion(Base):
    """Tabla 6: regla del usuario. Tiene prioridad sobre el modelo (H0006).

    condiciones = {"palabras": [...], "coincidir": "alguna" | "todas",
                   "monto_min": "1000.00" | null, "monto_max": ... | null}
    """

    __tablename__ = "regla_categorizacion"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), index=True
    )
    nombre: Mapped[str] = mapped_column(String(100))
    descripcion: Mapped[str | None] = mapped_column(Text)
    condiciones: Mapped[dict] = mapped_column(JSONB)
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categoria.id", ondelete="CASCADE"))
    prioridad: Mapped[int] = mapped_column(Integer, default=100)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    creado: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    categoria: Mapped[Categoria] = relationship(viewonly=True)


class CategorizacionAutomatica(Base):
    """Tabla 7: cada sugerencia automática (D4: referencia al movimiento unificado)."""

    __tablename__ = "categorizacion_automatica"
    __table_args__ = (
        CheckConstraint(
            "metodo IN ('REGLA', 'HISTORIAL', 'MODELO', 'OTROS')", name="metodo_valido"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    movimiento_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("movimiento.id", ondelete="CASCADE"), index=True
    )
    categoria_sugerida_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categoria.id", ondelete="CASCADE")
    )
    confianza: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    modelo_utilizado: Mapped[str] = mapped_column(String(100))
    metodo: Mapped[str] = mapped_column(String(20))
    corregida: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
