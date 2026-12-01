"""proyección y alertas (Fase 5): modelo predictivo (Tabla 8), proyección mensual
(Tabla 10, absorbe la 9), alertas (Tabla 13), notificaciones (Tabla 14) y la preferencia
de recibir alertas por correo.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)
DINERO = sa.Numeric(18, 2)
MONEDAS = "'ARS', 'USD', 'EUR'"


def _fk_usuario(tabla: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["usuario_id"], ["usuario.id"], name=op.f(f"fk_{tabla}_usuario_id_usuario"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.add_column(
        "usuario",
        sa.Column("alertas_correo", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "modelo_predictivo",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("tipo_modelo", sa.String(50), nullable=False),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("algoritmo", sa.String(100), nullable=False),
        sa.Column("fecha_entrenamiento", TS, nullable=False),
        sa.Column("metricas", postgresql.JSONB(), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.CheckConstraint(
            "tipo_modelo IN ('REGRESION_LINEAL', 'ARIMA', 'PROPHET', 'OTRO')",
            name=op.f("ck_modelo_predictivo_tipo_modelo_valido"),
        ),
        sa.CheckConstraint(
            "estado IN ('ACTIVO', 'INACTIVO')", name=op.f("ck_modelo_predictivo_estado_valido")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_modelo_predictivo")),
        sa.UniqueConstraint("nombre", "version", name="uq_modelo_predictivo_nombre_version"),
    )

    op.create_table(
        "proyeccion_mensual",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("moneda", sa.String(10), nullable=False),
        sa.Column("mes", sa.String(7), nullable=False),
        sa.Column("saldo_inicial_proyectado", DINERO, nullable=False),
        sa.Column("saldo_final_proyectado", DINERO, nullable=False),
        sa.Column("intervalo_inferior", DINERO, nullable=True),
        sa.Column("intervalo_superior", DINERO, nullable=True),
        sa.Column("confianza", sa.Numeric(3, 2), nullable=False),
        sa.Column("modelo_id", sa.Uuid(), nullable=False),
        sa.Column("modelo_utilizado", sa.String(100), nullable=False),
        sa.Column("meses_historial", sa.Integer(), nullable=False),
        sa.Column("parcial", sa.Boolean(), nullable=False),
        sa.Column("fecha_generacion", TS, nullable=False),
        sa.CheckConstraint(
            f"moneda IN ({MONEDAS})", name=op.f("ck_proyeccion_mensual_moneda_valida")
        ),
        sa.CheckConstraint(
            "mes ~ '^[0-9]{4}-[0-9]{2}$'", name=op.f("ck_proyeccion_mensual_mes_valido")
        ),
        _fk_usuario("proyeccion_mensual"),
        sa.ForeignKeyConstraint(
            ["modelo_id"],
            ["modelo_predictivo.id"],
            name=op.f("fk_proyeccion_mensual_modelo_id_modelo_predictivo"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proyeccion_mensual")),
        sa.UniqueConstraint(
            "usuario_id", "moneda", "mes", name="uq_proyeccion_usuario_moneda_mes"
        ),
    )
    op.create_index(
        op.f("ix_proyeccion_mensual_usuario_id"), "proyeccion_mensual", ["usuario_id"]
    )

    op.create_table(
        "alerta",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("tipo", sa.String(50), nullable=False),
        sa.Column("severidad", sa.String(20), nullable=False),
        sa.Column("titulo", sa.String(150), nullable=False),
        sa.Column("mensaje", sa.Text(), nullable=False),
        sa.Column("fecha_creacion", TS, nullable=False),
        sa.Column("fecha_lectura", TS, nullable=True),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("clave", sa.String(200), nullable=False),
        sa.Column("moneda", sa.String(10), nullable=True),
        sa.Column("datos", postgresql.JSONB(), nullable=True),
        sa.Column("fecha_resolucion", TS, nullable=True),
        sa.CheckConstraint(
            "tipo IN ('QUIEBRE_CAJA', 'SALDO_BAJO', 'GASTO_ALTO', 'SUSCRIPCION', 'OTRA')",
            name=op.f("ck_alerta_tipo_valido"),
        ),
        sa.CheckConstraint(
            "severidad IN ('INFO', 'BAJA', 'MEDIA', 'ALTA', 'CRITICA')",
            name=op.f("ck_alerta_severidad_valida"),
        ),
        sa.CheckConstraint(
            "estado IN ('ACTIVA', 'LEIDA', 'RESUELTA')", name=op.f("ck_alerta_estado_valido")
        ),
        _fk_usuario("alerta"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alerta")),
    )
    op.create_index(
        "ux_alerta_vigente",
        "alerta",
        ["usuario_id", "clave"],
        unique=True,
        postgresql_where=sa.text("estado <> 'RESUELTA'"),
    )
    op.create_index("ix_alerta_usuario_fecha", "alerta", ["usuario_id", "fecha_creacion"])

    op.create_table(
        "notificacion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("tipo", sa.String(50), nullable=False),
        sa.Column("titulo", sa.String(150), nullable=False),
        sa.Column("mensaje", sa.Text(), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=True),
        sa.Column("fecha_creacion", TS, nullable=False),
        sa.Column("leida", sa.Boolean(), nullable=False),
        _fk_usuario("notificacion"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notificacion")),
    )
    op.create_index(
        "ix_notificacion_usuario_fecha", "notificacion", ["usuario_id", "fecha_creacion"]
    )


def downgrade() -> None:
    op.drop_table("notificacion")
    op.drop_table("alerta")
    op.drop_table("proyeccion_mensual")
    op.drop_table("modelo_predictivo")
    op.drop_column("usuario", "alertas_correo")
