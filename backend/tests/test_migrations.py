"""Valida la cadena de migraciones sobre Postgres real."""

from alembic.util.exc import CommandError
from sqlalchemy import inspect, text

from alembic import command
from app.db import get_engine
from tests.conftest import alembic_config


def test_upgrade_y_downgrade_completos():
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    assert "usuario" not in inspect(get_engine()).get_table_names()

    command.upgrade(cfg, "head")
    with get_engine().connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert version == "0010"
    tablas = set(inspect(get_engine()).get_table_names())
    assert {
        "usuario",
        "token_verificacion",
        "codigo_otp",
        "sesion_refresh",
        "auditoria",
        "baja_reciente",
        "categoria",
        "cuenta",
        "saldo_cuenta",
        "movimiento",
        "regla_categorizacion",
        "categorizacion_automatica",
        "modelo_predictivo",
        "proyeccion_mensual",
        "alerta",
        "notificacion",
        "escenario_simulacion",
        "escenario_movimiento",
    } <= tablas


def test_modelos_coinciden_con_migraciones():
    """Si alguien cambia un modelo sin migración, este test falla."""
    try:
        command.check(alembic_config())
    except CommandError as e:  # pragma: no cover - solo muestra la diferencia
        raise AssertionError(f"Modelos y migraciones no coinciden: {e}") from e
