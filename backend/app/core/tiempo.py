"""Zona horaria del negocio: las fechas "de hoy" se evalúan en hora argentina."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Argentina/Buenos_Aires")


def a_local(dt: datetime) -> datetime:
    """Convierte a hora argentina; si viene sin zona, se asume que ya es hora argentina."""
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)


def inicio_del_dia(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TZ)
