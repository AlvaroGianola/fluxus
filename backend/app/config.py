"""Configuración de la app, leída de variables de entorno (ver .env.example)."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "dev"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "fluxus"
    postgres_user: str = "fluxus"
    postgres_password: SecretStr = SecretStr("")
    postgres_test_db: str = "fluxus_test"

    # Si se define, tiene prioridad sobre las variables POSTGRES_*.
    database_url_override: str | None = None

    jwt_secret: SecretStr = SecretStr("")

    def _url(self, db: str) -> str:
        pwd = self.postgres_password.get_secret_value()
        return (
            f"postgresql+psycopg://{self.postgres_user}:{pwd}"
            f"@{self.postgres_host}:{self.postgres_port}/{db}"
        )

    @property
    def database_url(self) -> str:
        return self.database_url_override or self._url(self.postgres_db)

    @property
    def test_database_url(self) -> str:
        return self._url(self.postgres_test_db)


@lru_cache
def get_settings() -> Settings:
    return Settings()
