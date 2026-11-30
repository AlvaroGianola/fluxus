from app.config import Settings


def test_database_url_se_arma_desde_postgres_vars():
    s = Settings(
        postgres_host="h",
        postgres_port=5433,
        postgres_db="d",
        postgres_user="u",
        postgres_password="p",
        database_url_override=None,
    )
    assert s.database_url == "postgresql+psycopg://u:p@h:5433/d"


def test_override_tiene_prioridad():
    s = Settings(database_url_override="postgresql+psycopg://x:y@z/w")
    assert s.database_url == "postgresql+psycopg://x:y@z/w"


def test_secretos_no_se_muestran_en_repr():
    s = Settings(postgres_password="supersecreto", jwt_secret="otro")
    assert "supersecreto" not in repr(s)
    assert "otro" not in repr(s)
