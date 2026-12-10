"""Aplica las migraciones al arrancar la API (Fase 10, ADR-0020).

Igual que `alembic upgrade head`, salvo que si la base tiene una migración que esta imagen no
conoce (volvimos a una versión anterior) avisa y deja arrancar. Por eso cada migración tiene
que ser compatible con la versión anterior de la app.

Uso: python -m app.scripts.migrar
"""

import logging
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine

from alembic import command
from app.db import get_engine

log = logging.getLogger("fluxus.migrar")
BACKEND = Path(__file__).resolve().parents[2]


def migrar(engine: Engine) -> bool:
    """Devuelve False si la base es más nueva que esta imagen (no migra)."""
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option(
        "sqlalchemy.url", engine.url.render_as_string(hide_password=False).replace("%", "%%")
    )
    cfg.attributes["configure_logger"] = False
    # Por el nombre del archivo (file_template: <revisión>_<título>.py).
    versiones = (BACKEND / "alembic" / "versions").glob("*_*.py")
    conocidas = {v.name.split("_", 1)[0] for v in versiones}
    with engine.connect() as conn:
        actuales = set(MigrationContext.configure(conn).get_current_heads())
    if actuales - conocidas:
        log.warning("la base tiene una migración más nueva que esta versión: no se migra")
        return False
    command.upgrade(cfg, "head")
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    migrar(get_engine())
