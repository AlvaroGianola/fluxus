"""Worker de tareas programadas (APScheduler).

Jobs actuales:
- heartbeat (cada minuto),
- limpieza de tokens vencidos (diaria, 03:30),
- proyección y alertas de todos los usuarios activos (diaria, 04:00; CU-06/CU-09),
- métricas del modelo de proyección en su registro (al iniciar y los domingos; H0009/H0011).
- monitoreo: app, disco y antigüedad del backup (cada 10 minutos; Fase 10, ADR-0020),
- purga de cuentas que nunca se activaron (diaria, 03:45; Fase 8, ADR-0018).
"""

import logging
import signal
from datetime import timedelta
from types import FrameType

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.clock import get_clock
from app.db import get_engine
from app.email.mailer import get_mailer
from app.logging_config import configure_logging
from app.models import CodigoOtp, EstadoUsuario, SesionRefresh, TokenVerificacion, Usuario
from app.services import alertas, baja, monitor, proyeccion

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


def purgar_pendientes() -> int:
    """Borra las cuentas sin activar con más de 7 días (liberan el correo)."""
    with Session(get_engine()) as session:
        borradas = baja.purgar_pendientes(session, get_clock().now())
    log.info("purga de cuentas sin activar: %d", borradas)
    return borradas


def proyeccion_nocturna() -> dict[str, int]:
    """Recalcula proyecciones y alertas de cada usuario activo (las que vencen con el paso
    del tiempo aunque el usuario no cargue nada: fin de mes, tendencia, quiebre cercano)."""
    ahora = get_clock().now()
    total = {"usuarios": 0, "alertas_nuevas": 0, "resueltas": 0, "errores": 0}
    with Session(get_engine()) as session:
        ids = list(
            session.scalars(select(Usuario.id).where(Usuario.estado == EstadoUsuario.ACTIVO))
        )
        for uid in ids:
            try:
                usuario = session.get(Usuario, uid)
                r = alertas.evaluar(session, usuario, ahora, get_mailer())
                total["alertas_nuevas"] += len(r.nuevas)
                total["resueltas"] += r.resueltas
            except Exception:
                session.rollback()
                total["errores"] += 1
                log.exception("proyección nocturna: falló un usuario")
            total["usuarios"] += 1
    log.info("proyección nocturna: %s", total)
    return total


def metricas_modelo(n_usuarios: int = 60) -> dict:
    """Valida el modelo de proyección (backtest sintético + agregado de usuarios reales, sin
    datos personales) y guarda las métricas en su fila de la Tabla 8."""
    from app.ml.evaluar_proyeccion import evaluar

    ahora = get_clock().now()
    metricas = {"sintetico": evaluar(n_usuarios)}
    maes, mapes = [], []
    with Session(get_engine()) as session:
        ids = list(
            session.scalars(select(Usuario.id).where(Usuario.estado == EstadoUsuario.ACTIVO))
        )
        for uid in ids:
            for moneda in proyeccion.monedas_proyectables(session, uid):
                v = proyeccion.precision(session, uid, moneda, ahora)
                if v.mae is not None:
                    maes.append(float(v.mae))
                if v.mape is not None:
                    mapes.append(float(v.mape))
        metricas["usuarios"] = {
            "series_evaluadas": len(maes),
            "mae_promedio": round(sum(maes) / len(maes), 2) if maes else None,
            "mape_promedio": round(sum(mapes) / len(mapes), 2) if mapes else None,
        }
        registro = proyeccion.asegurar_modelo(session, ahora)
        registro.metricas = metricas
        session.commit()
    log.info("métricas del modelo de proyección: %s", metricas["usuarios"])
    return metricas


_vigia = monitor.Vigia()


def monitorear() -> list[str]:
    return _vigia.revisar(get_settings(), get_clock().now(), get_mailer())


def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone="America/Argentina/Buenos_Aires")
    scheduler.add_job(heartbeat, "interval", minutes=1, id="heartbeat")
    scheduler.add_job(limpiar_tokens, "cron", hour=3, minute=30, id="limpiar_tokens")
    scheduler.add_job(purgar_pendientes, "cron", hour=3, minute=45, id="purgar_pendientes")
    scheduler.add_job(proyeccion_nocturna, "cron", hour=4, minute=0, id="proyeccion_nocturna")
    scheduler.add_job(
        metricas_modelo, "cron", day_of_week="sun", hour=4, minute=30, id="metricas_modelo"
    )
    if get_settings().es_produccion:
        scheduler.add_job(monitorear, "interval", minutes=10, id="monitorear")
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
    try:
        metricas_modelo()
    except Exception:
        log.exception("no se pudieron calcular las métricas del modelo de proyección")
    scheduler.start()


if __name__ == "__main__":
    main()
