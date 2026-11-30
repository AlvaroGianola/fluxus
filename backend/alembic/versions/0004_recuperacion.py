"""recuperación de contraseña: token_verificacion pasa a tener un propósito.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "token_verificacion",
        sa.Column("proposito", sa.String(20), nullable=False, server_default="ACTIVACION"),
    )
    op.create_check_constraint(
        op.f("ck_token_verificacion_proposito_valido"),
        "token_verificacion",
        "proposito IN ('ACTIVACION', 'RECUPERACION')",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_token_verificacion_proposito_valido"), "token_verificacion", type_="check"
    )
    op.drop_column("token_verificacion", "proposito")
