import pytest
from pydantic import ValidationError

from app.config import Settings

SECRETOS = {"jwt_secret": "j" * 32, "otp_secret": "o" * 32}


def test_database_url_se_arma_desde_postgres_vars():
    s = Settings(
        postgres_host="h",
        postgres_port=5433,
        postgres_db="d",
        postgres_user="u",
        postgres_password="p",
        database_url_override=None,
        **SECRETOS,
    )
    assert s.database_url == "postgresql+psycopg://u:p@h:5433/d"


def test_override_tiene_prioridad():
    s = Settings(database_url_override="postgresql+psycopg://x:y@z/w", **SECRETOS)
    assert s.database_url == "postgresql+psycopg://x:y@z/w"


def test_secretos_no_se_muestran_en_repr():
    s = Settings(postgres_password="supersecreto", jwt_secret="a" * 40, otp_secret="b" * 40)
    assert "supersecreto" not in repr(s)
    assert "a" * 40 not in repr(s)


@pytest.mark.parametrize("campo", ["jwt_secret", "otp_secret"])
def test_secretos_cortos_se_rechazan(campo):
    with pytest.raises(ValidationError):
        Settings(**{**SECRETOS, campo: "corto"})
