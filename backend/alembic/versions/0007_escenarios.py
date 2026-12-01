"""simulador what-if (Fase 6): escenarios (Tabla 11) y sus movimientos simulados (Tabla 12).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)
DINERO = sa.Numeric(18, 2)


def upgrade() -> None:
    op.create_table(
        "escenario_simulacion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("moneda", sa.String(10), nullable=False),
        sa.Column("fecha_creacion", TS, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("fecha_ejecucion", TS, nullable=True),
        sa.Column("resultado", postgresql.JSONB(), nullable=True),
        sa.CheckConstraint(
            "estado IN ('BORRADOR', 'EJECUTADO', 'ARCHIVADO', 'ELIMINADO')",
            name=op.f("ck_escenario_simulacion_estado_valido"),
        ),
        sa.CheckConstraint(
            "moneda IN ('ARS', 'USD', 'EUR')", name=op.f("ck_escenario_simulacion_moneda_valida")
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_escenario_simulacion_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_escenario_simulacion")),
    )
    op.create_index(
        "ix_escenario_usuario_estado", "escenario_simulacion", ["usuario_id", "estado"]
    )

    op.create_table(
        "escenario_movimiento",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("escenario_id", sa.Uuid(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=True),
        sa.Column("monto", DINERO, nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("es_modificacion", sa.Boolean(), nullable=False),
        sa.Column("categoria_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "tipo IN ('EGRESO', 'INGRESO')", name=op.f("ck_escenario_movimiento_tipo_valido")
        ),
        sa.CheckConstraint("monto > 0", name=op.f("ck_escenario_movimiento_monto_positivo")),
        sa.ForeignKeyConstraint(
            ["escenario_id"],
            ["escenario_simulacion.id"],
            name=op.f("fk_escenario_movimiento_escenario_id_escenario_simulacion"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categoria.id"],
            name=op.f("fk_escenario_movimiento_categoria_id_categoria"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_escenario_movimiento")),
    )
    op.create_index(
        op.f("ix_escenario_movimiento_escenario_id"), "escenario_movimiento", ["escenario_id"]
    )


def downgrade() -> None:
    op.drop_table("escenario_movimiento")
    op.drop_table("escenario_simulacion")
