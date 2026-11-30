"""Valida que la cadena de migraciones sube y baja completa sobre Postgres real."""

from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect, text

from alembic import command
from app.config import get_settings
from app.db import get_engine

BACKEND = Path(__file__).resolve().parents[1]


def _config() -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    cfg.attributes["configure_logger"] = False
    return cfg


def test_upgrade_y_downgrade_completos():
    cfg = _config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    with get_engine().connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert version == "0001"

    command.downgrade(cfg, "base")
    with get_engine().connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM alembic_version")).scalar_one() == 0

    command.upgrade(cfg, "head")
    assert "alembic_version" in inspect(get_engine()).get_table_names()
