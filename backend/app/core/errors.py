"""Errores de negocio con código estable y mensaje para el usuario.

La API responde siempre {"codigo": ..., "mensaje": ...} (más campos extra si hacen falta).
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core import mensajes


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        codigo: str,
        mensaje: str,
        headers: dict[str, str] | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(mensaje)
        self.status_code = status_code
        self.codigo = codigo
        self.mensaje = mensaje
        self.headers = headers
        self.extra = extra


def _app_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):  # pragma: no cover
        raise exc
    return JSONResponse(
        status_code=exc.status_code,
        content={"codigo": exc.codigo, "mensaje": exc.mensaje, **exc.extra},
        headers=exc.headers,
    )


def _validation_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):  # pragma: no cover
        raise exc
    # En el registro se usa el mensaje del CU-12 (A1); en el resto, uno genérico.
    mensaje = (
        mensajes.REGISTRO_DATOS_INVALIDOS
        if request.url.path.endswith("/auth/registro")
        else mensajes.DATOS_INVALIDOS
    )
    # Solo se devuelven los nombres de los campos, nunca los valores enviados.
    campos = sorted({".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()})
    return JSONResponse(
        status_code=422,
        content={"codigo": "DATOS_INVALIDOS", "mensaje": mensaje, "campos": campos},
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
