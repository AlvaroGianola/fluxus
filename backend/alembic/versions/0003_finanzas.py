"""finanzas: categoría (con las 7 del sistema), cuenta, saldo_cuenta y movimiento.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)
DINERO = sa.Numeric(18, 2)
MONEDAS = "moneda IN ('ARS', 'USD', 'EUR')"

# Categorías sugeridas por el TP (Tabla 5 y CU-03).
CATEGORIAS_SISTEMA = [
    ("Alimentación", "Supermercado, almacén, delivery y restaurantes", "#16a34a"),
    ("Transporte", "Combustible, transporte público, peajes y apps de viaje", "#2563eb"),
    ("Servicios", "Luz, gas, agua, internet, telefonía y suscripciones", "#9333ea"),
    ("Entretenimiento", "Salidas, streaming, juegos y espectáculos", "#db2777"),
    ("Impuestos", "Impuestos, tasas y contribuciones", "#b45309"),
    ("Salud", "Prepaga, farmacia y consultas", "#dc2626"),
    ("Otros", "Gastos sin una categoría identificada", "#64748b"),
]


def upgrade() -> None:
    categoria = op.create_table(
        "categoria",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=True),
        sa.Column("icono", sa.String(100), nullable=True),
        sa.Column("color", sa.String(20), nullable=True),
        sa.Column("categoria_padre_id", sa.Uuid(), nullable=True),
        sa.Column("es_sistema", sa.Boolean(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["categoria_padre_id"],
            ["categoria.id"],
            name=op.f("fk_categoria_categoria_padre_id_categoria"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_categoria_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categoria")),
    )
    op.create_index(op.f("ix_categoria_usuario_id"), "categoria", ["usuario_id"])
    op.bulk_insert(
        categoria,
        [
            {
                "id": uuid.uuid4(),
                "nombre": nombre,
                "descripcion": desc,
                "color": color,
                "es_sistema": True,
            }
            for nombre, desc, color in CATEGORIAS_SISTEMA
        ],
    )

    op.create_table(
        "cuenta",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("alias", sa.String(100), nullable=False),
        sa.Column("tipo", sa.String(30), nullable=False),
        sa.Column("moneda", sa.String(10), nullable=False),
        sa.Column("es_principal", sa.Boolean(), nullable=False),
        sa.Column("activa", sa.Boolean(), nullable=False),
        sa.Column("creado", TS, nullable=False),
        sa.CheckConstraint(
            "tipo IN ('CAJA_AHORRO', 'CUENTA_CORRIENTE', 'TARJETA_CREDITO', "
            "'TARJETA_DEBITO', 'OTRA')",
            name=op.f("ck_cuenta_tipo_valido"),
        ),
        sa.CheckConstraint(MONEDAS, name=op.f("ck_cuenta_moneda_valida")),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_cuenta_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cuenta")),
        sa.UniqueConstraint("id", "usuario_id", name="uq_cuenta_id_usuario"),
    )
    op.create_index(op.f("ix_cuenta_usuario_id"), "cuenta", ["usuario_id"])
    op.create_index(
        "ux_cuenta_principal",
        "cuenta",
        ["usuario_id"],
        unique=True,
        postgresql_where=sa.text("es_principal"),
    )

    op.create_table(
        "saldo_cuenta",
        sa.Column("cuenta_id", sa.Uuid(), nullable=False),
        sa.Column("moneda", sa.String(10), nullable=False),
        sa.Column("saldo", DINERO, nullable=False),
        sa.CheckConstraint(MONEDAS, name=op.f("ck_saldo_cuenta_moneda_valida")),
        sa.ForeignKeyConstraint(
            ["cuenta_id"],
            ["cuenta.id"],
            name=op.f("fk_saldo_cuenta_cuenta_id_cuenta"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("cuenta_id", "moneda", name=op.f("pk_saldo_cuenta")),
    )

    op.create_table(
        "movimiento",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("cuenta_id", sa.Uuid(), nullable=False),
        sa.Column("categoria_id", sa.Uuid(), nullable=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("monto", DINERO, nullable=False),
        sa.Column("moneda", sa.String(10), nullable=False),
        sa.Column("fecha", TS, nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=True),
        sa.Column("origen", sa.String(30), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("referencia_externa", sa.String(150), nullable=True),
        sa.Column("creado", TS, nullable=False),
        sa.Column("actualizado", TS, nullable=False),
        sa.CheckConstraint(
            "tipo IN ('INGRESO', 'GASTO', 'AJUSTE')", name=op.f("ck_movimiento_tipo_valido")
        ),
        sa.CheckConstraint(MONEDAS, name=op.f("ck_movimiento_moneda_valida")),
        sa.CheckConstraint(
            "origen IN ('MANUAL', 'BANCO', 'TARJETA', 'OTRO')",
            name=op.f("ck_movimiento_origen_valido"),
        ),
        sa.CheckConstraint(
            "estado IN ('PENDIENTE', 'PROCESADA', 'CATEGORIZADA', 'IGNORADA')",
            name=op.f("ck_movimiento_estado_valido"),
        ),
        sa.CheckConstraint(
            "monto > 0 OR (tipo = 'AJUSTE' AND monto <> 0)",
            name=op.f("ck_movimiento_monto_valido"),
        ),
        sa.ForeignKeyConstraint(
            ["cuenta_id", "usuario_id"],
            ["cuenta.id", "cuenta.usuario_id"],
            name="fk_movimiento_cuenta_usuario",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categoria.id"],
            name=op.f("fk_movimiento_categoria_id_categoria"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movimiento")),
    )
    op.create_index(op.f("ix_movimiento_cuenta_id"), "movimiento", ["cuenta_id"])
    op.create_index(op.f("ix_movimiento_categoria_id"), "movimiento", ["categoria_id"])
    op.create_index("ix_movimiento_usuario_fecha", "movimiento", ["usuario_id", "fecha"])


def downgrade() -> None:
    op.drop_table("movimiento")
    op.drop_table("saldo_cuenta")
    op.drop_table("cuenta")
    op.drop_table("categoria")
