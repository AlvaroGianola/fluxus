"""Fixtures comunes. Los tests usan la base fluxus_test, nunca la de desarrollo."""

import os
import re
import secrets
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Configuración de test ANTES de importar la app (los settings se cachean).
os.environ["APP_ENV"] = "dev"
os.environ["JWT_SECRET"] = secrets.token_hex(32)
os.environ["OTP_SECRET"] = secrets.token_hex(32)
os.environ["COOKIE_SECURE"] = "false"  # TestClient usa http://
os.environ["RATE_LIMIT_ENABLED"] = "false"  # se activa solo en su test
os.environ["APP_PUBLIC_URL"] = "http://fluxus.test"
# Modelo de categorización de los tests: uno reducido, entrenado una vez por sesión.
_MODELOS_TEST = tempfile.mkdtemp(prefix="fluxus-modelos-")
os.environ["MODELOS_DIR"] = _MODELOS_TEST

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from alembic import command  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.core.clock import Clock, get_clock  # noqa: E402
from app.db import Base, get_engine  # noqa: E402
from app.email.mailer import MailerError, get_mailer  # noqa: E402

os.environ["DATABASE_URL_OVERRIDE"] = Settings().test_database_url
get_settings.cache_clear()
get_engine.cache_clear()

BACKEND = Path(__file__).resolve().parents[1]
PASSWORD = "Segura123"
INICIO = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def alembic_config() -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session", autouse=True)
def _esquema() -> None:
    command.upgrade(alembic_config(), "head")


@pytest.fixture(scope="session", autouse=True)
def _modelo_nlp() -> None:
    from app.ml.categorizador import entrenar
    from app.ml.dataset import generar
    from app.services.categorizacion import get_modelo

    entrenar(generar(n_por_categoria=300)).guardar(Path(_MODELOS_TEST))
    get_modelo.cache_clear()


@pytest.fixture(autouse=True)
def _base_limpia() -> Iterator[None]:
    """Cada test arranca con las tablas vacías, salvo las categorías del sistema.

    Se usa DELETE en orden de dependencias (no TRUNCATE ... CASCADE, que vaciaría también
    `categoria` por su FK a usuario y borraría las categorías que crea la migración).
    """
    yield
    with get_engine().begin() as conn:
        for tabla in reversed(Base.metadata.sorted_tables):
            if tabla.name == "categoria":
                conn.execute(text("DELETE FROM categoria WHERE NOT es_sistema"))
            else:
                conn.execute(tabla.delete())


# ------------------------------------------------------------------ dobles
class FrozenClock(Clock):
    def __init__(self, inicio: datetime = INICIO) -> None:
        self.t = inicio

    def now(self) -> datetime:
        return self.t

    def advance(self, **kwargs: float) -> None:
        self.t += timedelta(**kwargs)


@dataclass
class Correo:
    destinatario: str
    asunto: str
    texto: str


@dataclass
class FakeMailer:
    enviados: list[Correo] = field(default_factory=list)
    fallar: bool = False

    def enviar(self, destinatario: str, asunto: str, texto: str) -> None:
        if self.fallar:
            raise MailerError("SMTP caído (simulado)")
        self.enviados.append(Correo(destinatario, asunto, texto))

    def ultimo(self, destinatario: str) -> Correo:
        for c in reversed(self.enviados):
            if c.destinatario == destinatario:
                return c
        raise AssertionError(f"no hay correos para {destinatario}")

    def token_activacion(self, destinatario: str) -> str:
        m = re.search(r"token=([\w-]+)", self.ultimo(destinatario).texto)
        assert m, "el correo no tiene enlace de activación"
        return m.group(1)

    def codigo_otp(self, destinatario: str) -> str:
        m = re.search(r"\b(\d{6})\b", self.ultimo(destinatario).texto)
        assert m, "el correo no tiene código"
        return m.group(1)


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock()


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@pytest.fixture
def client(clock: FrozenClock, mailer: FakeMailer) -> Iterator[TestClient]:
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_clock] = lambda: clock
    app.dependency_overrides[get_mailer] = lambda: mailer
    with TestClient(app) as c:
        yield c


# ------------------------------------------------------------------ helpers de flujo
@dataclass
class Flujo:
    client: TestClient
    mailer: FakeMailer

    def registrar(self, email: str = "ana@example.com", password: str = PASSWORD, **extra):
        datos = {
            "nombre": "Ana",
            "email": email,
            "password": password,
            "password_confirmacion": password,
            "acepta_terminos": True,
            **extra,
        }
        return self.client.post("/api/auth/registro", json=datos)

    def activar(self, email: str = "ana@example.com"):
        token = self.mailer.token_activacion(email)
        return self.client.post("/api/auth/activar", json={"token": token})

    def usuario_activo(self, email: str = "ana@example.com", password: str = PASSWORD) -> None:
        assert self.registrar(email, password).status_code == 201
        assert self.activar(email).status_code == 200

    def login(self, email: str = "ana@example.com", password: str = PASSWORD):
        return self.client.post("/api/auth/login", json={"email": email, "password": password})

    def verificar(self, desafio_id: str, codigo: str):
        return self.client.post(
            "/api/auth/login/verificar", json={"desafio_id": desafio_id, "codigo": codigo}
        )

    def sesion(self, email: str = "ana@example.com", password: str = PASSWORD) -> dict:
        """Usuario activo + login + OTP. Devuelve el JSON de la sesión."""
        self.usuario_activo(email, password)
        r = self.login(email, password)
        assert r.status_code == 200, r.text
        r = self.verificar(r.json()["desafio_id"], self.mailer.codigo_otp(email))
        assert r.status_code == 200, r.text
        return r.json()


@pytest.fixture
def flujo(client: TestClient, mailer: FakeMailer) -> Flujo:
    return Flujo(client, mailer)


# ------------------------------------------------------------------ helpers financieros
@dataclass
class Api:
    """Cliente autenticado para los endpoints financieros."""

    client: TestClient
    headers: dict

    def get(self, path: str, **kw):
        return self.client.get(f"/api{path}", headers=self.headers, **kw)

    def post(self, path: str, json: dict | None = None):
        return self.client.post(f"/api{path}", json=json, headers=self.headers)

    def patch(self, path: str, json: dict):
        return self.client.patch(f"/api{path}", json=json, headers=self.headers)

    def delete(self, path: str):
        return self.client.delete(f"/api{path}", headers=self.headers)

    def cuenta(self, alias="Caja", tipo="CAJA_AHORRO", moneda="ARS", **extra) -> dict:
        r = self.post("/cuentas", {"alias": alias, "tipo": tipo, "moneda": moneda, **extra})
        assert r.status_code == 201, r.text
        return r.json()["cuenta"]

    def mov(self, tipo: str, cuenta_id: str, monto, **extra):
        return self.post(
            "/movimientos", {"tipo": tipo, "cuenta_id": cuenta_id, "monto": monto, **extra}
        )

    def saldos(self, cuenta_id: str) -> dict[str, str]:
        r = self.get("/cuentas", params={"incluir_archivadas": True})
        cuenta = next(c for c in r.json() if c["id"] == cuenta_id)
        return {s["moneda"]: s["saldo"] for s in cuenta["saldos"]}

    def categoria(self, nombre: str) -> str:
        return next(c["id"] for c in self.get("/categorias").json() if c["nombre"] == nombre)


@pytest.fixture
def api(flujo: Flujo) -> Api:
    sesion = flujo.sesion("ana@example.com")
    return Api(flujo.client, {"Authorization": f"Bearer {sesion['access_token']}"})


@pytest.fixture
def otro(flujo: Flujo, api: Api) -> Api:
    """Un segundo usuario, para probar el chequeo de propiedad."""
    sesion = flujo.sesion("beto@example.com")
    return Api(flujo.client, {"Authorization": f"Bearer {sesion['access_token']}"})
