"""Fase 10 (ADR-0020): configuración de producción, migraciones, bajas y monitoreo."""

import os
import ssl
import uuid
from datetime import timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_engine
from app.email import mailer as modulo_mailer
from app.email.mailer import MailerError
from app.models import BajaReciente, Usuario
from app.scripts import aplicar_bajas, migrar
from app.services import baja, monitor
from tests.conftest import INICIO

PROD = {
    "app_env": "oracle",
    "jwt_secret": "j" * 40,
    "otp_secret": "o" * 40,
    "postgres_password": "una-clave",
    "app_public_url": "https://fluxus.example.com",
    "cookie_secure": True,
    "rate_limit_enabled": True,
    "smtp_user": "u",
    "smtp_starttls": True,
}


# ---------------------------------------------------------------- configuración
def test_produccion_bien_configurada():
    assert Settings(**PROD).es_produccion


@pytest.mark.parametrize(
    "cambio",
    [
        {"app_public_url": "http://fluxus.example.com"},
        {"cookie_secure": False},
        {"rate_limit_enabled": False},
        {"smtp_starttls": False},
        {"postgres_password": "cambiar-esto"},
        {"otp_secret": "j" * 40},
    ],
)
@pytest.mark.parametrize("entorno", ["oracle", "home", "personal"])
def test_produccion_insegura_no_arranca(cambio, entorno):
    with pytest.raises(ValidationError):
        Settings(**{**PROD, **cambio, "app_env": entorno})


def test_localhost_sin_https_solo_en_el_personal():
    url = {"app_public_url": "http://localhost:8090"}
    assert Settings(**{**PROD, **url, "app_env": "personal"}).es_produccion
    with pytest.raises(ValidationError):
        Settings(**{**PROD, **url})


def test_en_desarrollo_se_permite():
    Settings(**{**PROD, "app_env": "dev", "cookie_secure": False})


def test_el_correo_verifica_el_certificado(monkeypatch):
    vistos = {}

    class Falso:
        def __init__(self, *a, **k): ...
        def __enter__(self):
            return self

        def __exit__(self, *a): ...
        def starttls(self, context=None):
            vistos["ctx"] = context

        def login(self, *a): ...
        def send_message(self, m): ...

    monkeypatch.setattr(modulo_mailer.smtplib, "SMTP", Falso)
    monkeypatch.setattr(modulo_mailer, "get_settings", lambda: Settings(**PROD))
    modulo_mailer.SmtpMailer().enviar("a@example.com", "x", "y")
    assert vistos["ctx"].verify_mode == ssl.CERT_REQUIRED
    assert vistos["ctx"].check_hostname


# ---------------------------------------------------------------- migraciones
def test_migrar_es_idempotente():
    assert migrar.migrar(get_engine()) is True


def test_migrar_tolera_una_base_mas_nueva():
    with get_engine().begin() as c:
        real = c.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        c.execute(text("UPDATE alembic_version SET version_num = '9999'"))
    try:
        assert migrar.migrar(get_engine()) is False
    finally:
        with get_engine().begin() as c:
            c.execute(text("UPDATE alembic_version SET version_num = :v"), {"v": real})


# ---------------------------------------------------------------- bajas y restauración
def test_la_baja_queda_anotada_y_se_reaplica(api, monkeypatch, capsys):
    uid = uuid.UUID(api.get("/me").json()["id"])
    # Lo que llega de un backup viejo: la cuenta todavía existe.
    monkeypatch.setattr("sys.stdin", iter([f"\ufeff{uid}\r\n", f"{uuid.uuid4()}\n", "\n"]))
    assert aplicar_bajas.main() == 0
    assert "Bajas reaplicadas: 1" in capsys.readouterr().out
    with Session(get_engine()) as s:
        assert s.get(Usuario, uid) is None
        assert s.get(BajaReciente, uid) is not None
        # Reaplicarla otra vez no falla.
        assert baja.aplicar_bajas(s, [uid], INICIO) == 0


def test_las_bajas_viejas_se_purgan():
    viejo, nuevo = uuid.uuid4(), uuid.uuid4()
    with Session(get_engine()) as s:
        s.add(BajaReciente(id=viejo, fecha=INICIO - timedelta(days=31)))
        s.add(BajaReciente(id=nuevo, fecha=INICIO - timedelta(days=15)))
        s.commit()
        baja.purgar_pendientes(s, INICIO)
        assert list(s.scalars(select(BajaReciente.id))) == [nuevo]


# ---------------------------------------------------------------- monitoreo
class Correo:
    def __init__(self):
        self.enviados, self.falla = [], False

    def enviar(self, destinatario, asunto, texto):
        if self.falla:
            raise MailerError("x")
        self.enviados.append((destinatario, asunto, texto))


@pytest.fixture
def vigilancia(tmp_path, monkeypatch):
    pedidos = []
    monkeypatch.setattr(monitor, "_pedir", pedidos.append)
    archivo = tmp_path / "fluxus-20261201.dump.age"
    archivo.write_bytes(b"x")
    os.utime(archivo, (INICIO.timestamp(), INICIO.timestamp()))
    s = Settings(
        **PROD,
        monitor_email="admin@example.com",
        monitor_ping_url="https://ping.example.com/x",
        monitor_backup_dir=str(tmp_path),
        monitor_disco_pct=101,
    )
    return s, monitor.Vigia(), Correo(), pedidos, tmp_path


def test_todo_bien_no_manda_correo_y_avisa_afuera(vigilancia):
    s, vigia, correo, pedidos, _ = vigilancia
    assert vigia.revisar(s, INICIO, correo) == []
    assert correo.enviados == []
    assert pedidos == [s.monitor_url, "https://ping.example.com/x"]


def test_backup_viejo_avisa_una_vez_por_dia_y_cuando_se_resuelve(vigilancia):
    s, vigia, correo, pedidos, _ = vigilancia
    t = INICIO + timedelta(hours=27)
    assert vigia.revisar(s, t, correo) == ["El último backup tiene 27 horas."]
    vigia.revisar(s, t + timedelta(minutes=10), correo)
    assert len(correo.enviados) == 1
    vigia.revisar(s, t + timedelta(hours=24), correo)
    assert len(correo.enviados) == 2
    assert "https://ping.example.com/x" not in pedidos  # con problemas no se avisa afuera
    vigia.revisar(s, INICIO, correo)
    assert correo.enviados[-1][1] == "Fluxus: problema resuelto"


def test_sin_backups_o_con_error(vigilancia):
    s, vigia, correo, _, carpeta = vigilancia
    (carpeta / "ULTIMO_ERROR").touch()
    assert "errores" in vigia.revisar(s, INICIO, correo)[0]
    for f in carpeta.glob("*.age"):
        f.unlink()
    assert vigia.revisar(s, INICIO, correo) == ["No hay ningún backup."]


def test_disco_lleno_y_app_caida(vigilancia, monkeypatch):
    s, vigia, correo, *_ = vigilancia

    def caida(_url):
        raise OSError

    monkeypatch.setattr(monitor, "_pedir", caida)
    problemas = vigia.revisar(s.model_copy(update={"monitor_disco_pct": 0}), INICIO, correo)
    assert problemas[0] == "La app no responde (OSError)."
    assert problemas[1].startswith("Disco al ")


def test_si_el_correo_falla_se_reintenta(vigilancia):
    s, vigia, correo, *_ = vigilancia
    t = INICIO + timedelta(hours=27)
    correo.falla = True
    vigia.revisar(s, t, correo)
    correo.falla = False
    vigia.revisar(s, t + timedelta(minutes=10), correo)
    assert len(correo.enviados) == 1


def test_pedir_rechaza_otros_esquemas():
    with pytest.raises(ValueError):
        monitor._pedir("file:///etc/passwd")


# ---------------------------------------------------------------- hallazgo del escaneo ZAP
def test_un_caracter_nulo_es_un_dato_invalido(api):
    r = api.patch("/me", {"nombre": "a\x00b"})
    assert r.status_code == 422
    assert r.json()["codigo"] == "DATOS_INVALIDOS"
    assert api.get("/movimientos", params={"texto": "a\x00b"}).status_code in (200, 422)
    assert api.get("/me").status_code == 200


def test_los_errores_de_sql_no_muestran_los_valores():
    with pytest.raises(DBAPIError) as e, get_engine().connect() as c:
        c.execute(text("SELECT CAST(:v AS integer)"), {"v": "dato-privado"})
    assert "parameters hidden" in str(e.value)
