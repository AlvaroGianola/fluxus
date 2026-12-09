"""operación multiusuario (Fase 9): rol ADMIN y ventana de gracia del refresh.

- usuario.rol admite 'ADMIN' (administra usuarios; también usa las finanzas).
- sesion_refresh.rotado_en: cuándo se rotó el token. Distingue la rotación (con ventana
  de gracia) de la revocación por logout, cambio de contraseña o suspensión (sin gracia).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROL = op.f("ck_usuario_rol_valido")


def upgrade() -> None:
    op.drop_constraint(ROL, "usuario", type_="check")
    op.create_check_constraint(ROL, "usuario", "rol IN ('USUARIO', 'DEMO', 'ADMIN')")
    op.add_column("sesion_refresh", sa.Column("rotado_en", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("sesion_refresh", "rotado_en")
    op.execute("UPDATE usuario SET rol = 'USUARIO' WHERE rol = 'ADMIN'")
    op.drop_constraint(ROL, "usuario", type_="check")
    op.create_check_constraint(ROL, "usuario", "rol IN ('USUARIO', 'DEMO')")
