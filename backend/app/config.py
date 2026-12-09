"""Configuración de la app, leída de variables de entorno (ver .env.example)."""

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LEN = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    app_env: str = "dev"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    # URL pública del frontend: base de los enlaces que van por correo.
    app_public_url: str = "http://localhost:5173"

    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "fluxus"
    postgres_user: str = "fluxus"
    postgres_password: SecretStr = SecretStr("")
    postgres_test_db: str = "fluxus_test"

    # Si se define, tiene prioridad sobre las variables POSTGRES_*.
    database_url_override: str | None = None

    # Seguridad
    jwt_secret: SecretStr = SecretStr("")
    otp_secret: SecretStr = SecretStr("")
    jwt_access_minutes: int = 15
    refresh_days: int = 7
    cookie_secure: bool = True
    rate_limit_enabled: bool = True
    # Fase 9 (ADR-0019): un refresh recién rotado se acepta de nuevo durante estos segundos
    # (una recarga que corta la renovación no cierra la sesión). 0 = sin gracia.
    refresh_gracia_segundos: int = 20

    # Fase 9: operación multiusuario
    registro_abierto: bool = True
    cuota_cuentas: int = 20
    cuota_movimientos: int = 50_000
    cuota_reglas: int = 200
    cuota_escenarios: int = 50

    # Categorización automática (Fase 4)
    modelos_dir: str = "/opt/fluxus/modelos"
    nlp_umbral: float = 0.55

    # Correo
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = "Fluxus <no-reply@fluxus.local>"
    smtp_starttls: bool = False
    smtp_timeout: int = 10

    @model_validator(mode="after")
    def _secretos_obligatorios(self) -> "Settings":
        for nombre in ("jwt_secret", "otp_secret"):
            valor = getattr(self, nombre).get_secret_value()
            if len(valor) < MIN_SECRET_LEN:
                raise ValueError(
                    f"{nombre.upper()} debe tener al menos {MIN_SECRET_LEN} caracteres "
                    "(scripts/dev.ps1 lo genera solo)"
                )
        return self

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

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()
