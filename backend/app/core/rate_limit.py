"""Rate limiting con slowapi (memoria del proceso: hay una sola instancia de la API)."""

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import get_settings
from app.core import mensajes

LIMITE_LOGIN = "10/minute"
LIMITE_VERIFICAR = "10/minute"
LIMITE_REGISTRO = "5/hour"
LIMITE_REENVIO = "3/hour"
LIMITE_ACTIVAR = "20/hour"
LIMITE_REFRESH = "30/minute"
LIMITE_REENVIO_OTP = "5/minute"
LIMITE_RECUPERAR = "5/hour"
LIMITE_CAMBIO_PASSWORD = "5/minute"
LIMITE_IMPORTAR = "20/hour"  # previsualizar + confirmar cuentan por separado
LIMITE_BAJA = "10/minute"  # CU-15: solicitar, confirmar y reenviar
LIMITE_EXPORTAR = "10/hour"  # exportación completa de los datos del usuario
LIMITE_ADMIN = "60/minute"  # Fase 9: panel de administración

limiter = Limiter(key_func=get_remote_address, enabled=get_settings().rate_limit_enabled)


def rate_limit_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RateLimitExceeded):  # pragma: no cover
        raise exc
    return JSONResponse(
        status_code=429,
        content={"codigo": "DEMASIADAS_SOLICITUDES", "mensaje": mensajes.DEMASIADAS_SOLICITUDES},
        headers={"Retry-After": "60"},
    )
