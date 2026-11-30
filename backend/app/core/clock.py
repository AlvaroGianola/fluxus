"""Reloj inyectable: permite probar vencimientos (24 h, 10 min, 15 min) sin esperar."""

from datetime import UTC, datetime


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


_clock = Clock()


def get_clock() -> Clock:
    """Dependencia de FastAPI; los tests la reemplazan por un reloj congelado."""
    return _clock
