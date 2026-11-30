"""Worker de tareas programadas (APScheduler).

En la Fase 0 solo corre un heartbeat. En fases siguientes se agregan la proyección
nocturna, el motor de alertas y el reset de la demo.
"""

import logging
import signal
from types import FrameType

from apscheduler.schedulers.blocking import BlockingScheduler

from app.config import get_settings
from app.logging_config import configure_logging

log = logging.getLogger("fluxus.worker")


def heartbeat() -> None:
    log.info("heartbeat")


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="America/Argentina/Buenos_Aires")
    scheduler.add_job(heartbeat, "interval", minutes=1, id="heartbeat")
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
