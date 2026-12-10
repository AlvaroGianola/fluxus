"""Configuración de la app, leída de variables de entorno (ver .env.example)."""

from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LEN = 32
ENTORNOS_PRODUCCION = ("home", "oracle", "personal")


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

    # Monitoreo (Fase 10, ADR-0020): lo corre el worker. Sin MONITOR_EMAIL solo deja logs.
    monitor_email: str = ""
    monitor_url: str = "http://web:8080/api/health"
    # Aviso "sigo vivo" a un servicio externo (p. ej. healthchecks.io): si el servidor entero
    # se cae, deja de llegar y el que avisa es el servicio. Vacío = sin aviso externo.
    monitor_ping_url: SecretStr = SecretStr("")
    monitor_backup_dir: str = "/backups"
    monitor_backup_horas: int = 26
    monitor_disco_pct: int = 85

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

    @model_validator(mode="after")
    def _produccion_segura(self) -> "Settings":
        """En producción la app no arranca con una configuración insegura (Fase 10)."""
        if not self.es_produccion:
            return self
        errores = []
        for nombre in ("jwt_secret", "otp_secret", "postgres_password"):
            valor = getattr(self, nombre).get_secret_value()
            if not valor or "cambiar-esto" in valor:
                errores.append(f"{nombre.upper()} sin definir")
        if self.jwt_secret.get_secret_value() == self.otp_secret.get_secret_value():
            errores.append("JWT_SECRET y OTP_SECRET tienen que ser distintos")
        # El personal arranca en la propia PC (localhost), antes de configurar Tailscale.
        local = self.app_env == "personal" and self.app_public_url.startswith("http://localhost:")
        if not (local or self.app_public_url.startswith("https://")):
            errores.append("APP_PUBLIC_URL tiene que empezar con https://")
        if not self.cookie_secure:
            errores.append("COOKIE_SECURE tiene que ser true")
        if not self.rate_limit_enabled:
            errores.append("RATE_LIMIT_ENABLED tiene que ser true")
        if self.smtp_user and not self.smtp_starttls:
            errores.append("SMTP_STARTTLS tiene que ser true (la clave viajaría sin cifrar)")
        if errores:
            raise ValueError("configuración de producción insegura: " + "; ".join(errores))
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
    def es_produccion(self) -> bool:
        return self.app_env in ENTORNOS_PRODUCCION

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()
