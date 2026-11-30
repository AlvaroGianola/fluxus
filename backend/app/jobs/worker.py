"""Worker de tareas programadas (APScheduler).

Jobs actuales: heartbeat (cada minuto) y limpieza de tokens vencidos (diaria).
En fases siguientes se agregan la proyección nocturna, las alertas y el reset de la demo.
"""

import logging
import signal
from datetime import timedelta
from types import FrameType

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.clock import get_clock
from app.db import get_engine
from app.logging_config import configure_logging
from app.models import CodigoOtp, SesionRefresh, TokenVerificacion

log = logging.getLogger("fluxus.worker")

# Se conservan un día después de vencer/usarse, por si hace falta revisar algo.
MARGEN = timedelta(days=1)


def heartbeat() -> None:
    log.info("heartbeat")


def limpiar_tokens() -> dict[str, int]:
    """Borra enlaces de activación, OTP y refresh vencidos o usados hace más de un día."""
    limite = get_clock().now() - MARGEN
    borrados: dict[str, int] = {}
    with Session(get_engine()) as session:
        for modelo, usado in (
            (TokenVerificacion, TokenVerificacion.usado_en),
            (CodigoOtp, CodigoOtp.usado_en),
            (SesionRefresh, SesionRefresh.revocado_en),
        ):
            resultado = session.execute(
                delete(modelo).where(or_(modelo.expira < limite, usado < limite))
            )
            borrados[modelo.__tablename__] = resultado.rowcount
        session.commit()
    log.info("limpieza de tokens: %s", borrados)
    return borrados


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="America/Argentina/Buenos_Aires")
    scheduler.add_job(heartbeat, "interval", minutes=1, id="heartbeat")
    scheduler.add_job(limpiar_tokens, "cron", hour=3, minute=30, id="limpiar_tokens")
    return scheduler


def main() -> None:
    configure_logging(get_settings().log_level)
    scheduler = build_scheduler()

    def _stop(signum: int, _frame: FrameType | None) -> None:
        log.info("señal %s recibida, apagando el worker", signum)
        scheduler.shutdown(wait=False)

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    log.info("worker iniciado")
    heartbeat()
    scheduler.start()


if __name__ == "__main__":
    main()
