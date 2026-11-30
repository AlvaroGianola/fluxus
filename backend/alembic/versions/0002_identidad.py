"""identidad: usuario, tokens de verificación, OTP, refresh y auditoría (Fase 2).

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "usuario",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("email", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("fecha_registro", TS, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("ultimo_login", TS, nullable=True),
        sa.Column("intentos_fallidos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bloqueado_hasta", TS, nullable=True),
        sa.Column("rol", sa.String(20), nullable=False, server_default="USUARIO"),
        sa.CheckConstraint(
            "estado IN ('PENDIENTE_VALIDACION', 'ACTIVO', 'INACTIVO', 'SUSPENDIDO', 'ELIMINADO')",
            name=op.f("ck_usuario_estado_valido"),
        ),
        sa.CheckConstraint("rol IN ('USUARIO', 'DEMO')", name=op.f("ck_usuario_rol_valido")),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_usuario_email_minusculas")),
        sa.CheckConstraint(
            "intentos_fallidos >= 0", name=op.f("ck_usuario_intentos_no_negativos")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usuario")),
        sa.UniqueConstraint("email", name=op.f("uq_usuario_email")),
    )

    op.create_table(
        "token_verificacion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("creado", TS, nullable=False),
        sa.Column("expira", TS, nullable=False),
        sa.Column("usado_en", TS, nullable=True),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_token_verificacion_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_token_verificacion")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_token_verificacion_token_hash")),
    )
    op.create_index(
        op.f("ix_token_verificacion_usuario_id"), "token_verificacion", ["usuario_id"]
    )

    op.create_table(
        "codigo_otp",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("codigo_hash", sa.String(64), nullable=False),
        sa.Column("creado", TS, nullable=False),
        sa.Column("expira", TS, nullable=False),
        sa.Column("usado_en", TS, nullable=True),
        sa.Column("reenvios", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_codigo_otp_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_codigo_otp")),
    )
    op.create_index(op.f("ix_codigo_otp_usuario_id"), "codigo_otp", ["usuario_id"])

    op.create_table(
        "sesion_refresh",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=False),
        sa.Column("familia", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("creado", TS, nullable=False),
        sa.Column("expira", TS, nullable=False),
        sa.Column("revocado_en", TS, nullable=True),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_sesion_refresh_usuario_id_usuario"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sesion_refresh")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sesion_refresh_token_hash")),
    )
    op.create_index(op.f("ix_sesion_refresh_usuario_id"), "sesion_refresh", ["usuario_id"])
    op.create_index(op.f("ix_sesion_refresh_familia"), "sesion_refresh", ["familia"])

    op.create_table(
        "auditoria",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("usuario_id", sa.Uuid(), nullable=True),
        sa.Column("accion", sa.String(100), nullable=False),
        sa.Column("entidad", sa.String(100), nullable=False),
        sa.Column("entidad_id", sa.Uuid(), nullable=True),
        sa.Column("fecha", TS, nullable=False),
        sa.Column("ip", sa.String(45), nullable=True),
        sa.Column("detalle", postgresql.JSONB(), nullable=True),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuario.id"],
            name=op.f("fk_auditoria_usuario_id_usuario"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auditoria")),
    )
    op.create_index(op.f("ix_auditoria_usuario_id"), "auditoria", ["usuario_id"])
    op.create_index(op.f("ix_auditoria_fecha"), "auditoria", ["fecha"])


def downgrade() -> None:
    op.drop_table("auditoria")
    op.drop_table("sesion_refresh")
    op.drop_table("codigo_otp")
    op.drop_table("token_verificacion")
    op.drop_table("usuario")
