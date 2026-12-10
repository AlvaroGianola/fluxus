"""Monitoreo de producción (Fase 10, ADR-0020). Lo corre el worker cada 10 minutos.

Revisa que la app responda, el espacio en disco y que haya un backup reciente. Avisa por
correo cuando algo empieza a fallar, lo recuerda cada 24 h y avisa cuando se resuelve. Si está
todo bien, además le pega a MONITOR_PING_URL (interruptor de hombre muerto).
"""

import logging
import shutil
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from app.config import Settings
from app.email.mailer import Mailer, MailerError

log = logging.getLogger(__name__)

RECORDATORIO = timedelta(hours=24)
PATRON_BACKUP = "fluxus-*.dump.age"


def _pedir(url: str) -> None:
    if not url.startswith(("http://", "https://")):
        raise ValueError("solo http o https")
    with urllib.request.urlopen(url, timeout=10) as r:  # noqa: S310  (esquema validado)
        r.read(1024)


def _app_responde(s: Settings) -> str | None:
    try:
        _pedir(s.monitor_url)
    except (OSError, ValueError) as e:
        return f"La app no responde ({type(e).__name__})."
    return None


def _disco(s: Settings) -> str | None:
    uso = shutil.disk_usage(s.monitor_backup_dir if Path(s.monitor_backup_dir).is_dir() else "/")
    # Sobre lo disponible para usuarios comunes, igual que df.
    pct = round(uso.used * 100 / (uso.used + uso.free))
    return f"Disco al {pct} %." if pct >= s.monitor_disco_pct else None


def _backup(s: Settings, ahora: datetime) -> str | None:
    fechas = [f.stat().st_mtime for f in Path(s.monitor_backup_dir).glob(PATRON_BACKUP)]
    if not fechas:
        return "No hay ningún backup."
    horas = (ahora.timestamp() - max(fechas)) / 3600
    if horas > s.monitor_backup_horas:
        return f"El último backup tiene {horas:.0f} horas."
    if (Path(s.monitor_backup_dir) / "ULTIMO_ERROR").exists():
        return "El último backup terminó con errores (ver los logs del servicio backup)."
    return None


class Vigia:
    """Recuerda qué estaba fallando, para no mandar el mismo correo cada 10 minutos."""

    def __init__(self) -> None:
        self.activos: dict[str, datetime] = {}  # clave -> cuándo se avisó por última vez

    def revisar(self, s: Settings, ahora: datetime, mailer: Mailer) -> list[str]:
        controles = {
            "app": _app_responde(s),
            "disco": _disco(s),
            "backup": _backup(s, ahora),
        }
        problemas = {k: v for k, v in controles.items() if v is not None}
        for texto in problemas.values():
            log.error("monitoreo: %s", texto)

        avisar = {
            k: v
            for k, v in problemas.items()
            if k not in self.activos or ahora - self.activos[k] >= RECORDATORIO
        }
        resueltos = [k for k in self.activos if k not in problemas]
        if avisar or resueltos:
            lineas = [*avisar.values(), *(f"Resuelto: {k}." for k in resueltos)]
            titulo = "problema en el servidor" if avisar else "problema resuelto"
            if self._enviar(s, mailer, f"Fluxus: {titulo}", "\n".join(lineas)):
                for k in avisar:
                    self.activos[k] = ahora
                for k in resueltos:
                    del self.activos[k]

        ping = s.monitor_ping_url.get_secret_value()
        if not problemas and ping:
            try:
                _pedir(ping)
            except (OSError, ValueError) as e:
                log.warning("monitoreo: no salió el aviso externo (%s)", type(e).__name__)
        return list(problemas.values())

    @staticmethod
    def _enviar(s: Settings, mailer: Mailer, asunto: str, texto: str) -> bool:
        if not s.monitor_email:
            return True
        try:
            mailer.enviar(s.monitor_email, asunto, texto)
        except MailerError:
            return False  # se reintenta en la próxima vuelta
        return True
