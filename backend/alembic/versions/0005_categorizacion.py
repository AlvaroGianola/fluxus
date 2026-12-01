"""categorización automática (Fase 4): reglas (Tabla 6), sugerencias (Tabla 7) y origen
de la categoría en movimiento.

Los gastos existentes se completan: los que están en "Otros" quedan con origen OTROS (se
pueden recategorizar) y el resto con MANUAL (los eligió el usuario).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)
ORIGENES = "'MANUAL', 'REGLA', 'HISTORIAL', 'MODELO', 'OTROS'"


def upgrade() -> None:
    op.add_column("movimiento", sa.Column("categoria_origen", sa.String(20), nullable=True))
    op.add_column(
        "movimiento", sa.Column("categoria_confianza", sa.Numeric(3, 2), nullable=True)
    )
    op.create_check_constraint(
        op.f("ck_movimiento_categoria_origen_valido"),
        "movimiento",
        f"categoria_origen IS NULL OR categoria_origen IN ({ORIGENES})",
    )
    op.execute(
        """
        UPDATE movimiento m SET categoria_origen =
            CASE WHEN c.nombre = 'Otros' AND c.es_sistema THEN 'OTROS' ELSE 'MANUAL' END
        FROM categoria c
        WHERE m.categoria_id = c.id AND m.tipo = 'GASTO'
        """
    )

    op.create_table(
        "regla_categorizacion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("condiciones", postgresql.JSONB(), nullable=False),
        sa.Column("categoria_id", sa.Uuid(), nullable=False),
        sa.Column("prioridad", sa.Integer(), nullable=False),
        sa.Column("activa", sa.Boolean(), nullable=False),
        sa.Column("creado", TS, nullable=False),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_regla_categorizacion_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categoria.id"],
            name=op.f("fk_regla_categorizacion_categoria_id_categoria"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_regla_categorizacion")),
    )
    op.create_index(
        op.f("ix_regla_categorizacion_usuario_id"), "regla_categorizacion", ["usuario_id"]
    )

    op.create_table(
        "categorizacion_automatica",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("movimiento_id", sa.Uuid(), nullable=False),
        sa.Column("categoria_sugerida_id", sa.Uuid(), nullable=False),
        sa.Column("confianza", sa.Numeric(3, 2), nullable=False),
        sa.Column("modelo_utilizado", sa.String(100), nullable=False),
        sa.Column("metodo", sa.String(20), nullable=False),
        sa.Column("corregida", sa.Boolean(), nullable=False),
        sa.Column("fecha", TS, nullable=False),
        sa.CheckConstraint(
            "metodo IN ('REGLA', 'HISTORIAL', 'MODELO', 'OTROS')",
            name=op.f("ck_categorizacion_automatica_metodo_valido"),
        ),
        sa.ForeignKeyConstraint(
            ["movimiento_id"],
            ["movimiento.id"],
            name=op.f("fk_categorizacion_automatica_movimiento_id_movimiento"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["categoria_sugerida_id"],
            ["categoria.id"],
            name=op.f("fk_categorizacion_automatica_categoria_sugerida_id_categoria"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categorizacion_automatica")),
    )
    op.create_index(
        op.f("ix_categorizacion_automatica_movimiento_id"),
        "categorizacion_automatica",
        ["movimiento_id"],
    )


def downgrade() -> None:
    op.drop_table("categorizacion_automatica")
    op.drop_table("regla_categorizacion")
    op.drop_constraint(
        op.f("ck_movimiento_categoria_origen_valido"), "movimiento", type_="check"
    )
    op.drop_column("movimiento", "categoria_confianza")
    op.drop_column("movimiento", "categoria_origen")
