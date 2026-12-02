"""cuenta y privacidad (Fase 8): baja de cuenta (CU-15) y aceptación de términos.

- codigo_otp.proposito: el mismo desafío por correo sirve para el login (CU-13) y para
  confirmar la baja (CU-15); cada flujo solo acepta los suyos.
- codigo_otp.intentos: intentos fallidos del código de baja (a los 5 deja de servir).
- usuario.baja_intentos / baja_bloqueada_hasta: bloqueo de 15 minutos tras 5 contraseñas
  incorrectas en la baja (CU-15 A2), separado del bloqueo del login.
- usuario.terminos_version / terminos_aceptados_en: versión de los términos y la política
  de privacidad que aceptó el usuario (NULL = cuentas anteriores, se pide al entrar).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.add_column(
        "codigo_otp",
        sa.Column("proposito", sa.String(10), nullable=False, server_default="LOGIN"),
    )
    op.add_column(
        "codigo_otp", sa.Column("intentos", sa.Integer(), nullable=False, server_default="0")
    )
    op.create_check_constraint(
        op.f("ck_codigo_otp_proposito_valido"), "codigo_otp", "proposito IN ('LOGIN', 'BAJA')"
    )
    op.add_column(
        "usuario", sa.Column("baja_intentos", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("usuario", sa.Column("baja_bloqueada_hasta", TS, nullable=True))
    op.add_column("usuario", sa.Column("terminos_version", sa.String(20), nullable=True))
    op.add_column("usuario", sa.Column("terminos_aceptados_en", TS, nullable=True))


def downgrade() -> None:
    op.drop_column("usuario", "terminos_aceptados_en")
    op.drop_column("usuario", "terminos_version")
    op.drop_column("usuario", "baja_bloqueada_hasta")
    op.drop_column("usuario", "baja_intentos")
    op.drop_constraint(op.f("ck_codigo_otp_proposito_valido"), "codigo_otp", type_="check")
    op.drop_column("codigo_otp", "intentos")
    op.drop_column("codigo_otp", "proposito")
