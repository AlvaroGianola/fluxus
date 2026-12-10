"""Errores de negocio con código estable y mensaje para el usuario.

La API responde siempre {"codigo": ..., "mensaje": ...} (más campos extra si hacen falta).
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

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


def _mensaje_validacion(metodo: str, path: str) -> str:
    """Mensaje del caso de uso que corresponde a cada formulario (o uno genérico)."""
    if path.endswith("/auth/registro"):
        return mensajes.REGISTRO_DATOS_INVALIDOS  # CU-12 A1
    if path.endswith("/movimientos") and metodo == "POST":
        return mensajes.MOVIMIENTO_DATOS_INVALIDOS  # CU-01 alternativo
    if "/movimientos/" in path and metodo == "PATCH":
        return mensajes.MODIFICAR_DATOS_INVALIDOS  # CU-14 A1
    if ("/simulaciones" in path or "/escenarios" in path) and metodo in ("POST", "PATCH"):
        return mensajes.SIMULACION_DATOS_INVALIDOS  # CU-07 A1
    if "/cuentas" in path and metodo in ("POST", "PATCH"):
        return mensajes.CUENTA_DATOS_INVALIDOS
    return mensajes.DATOS_INVALIDOS


def _validation_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):  # pragma: no cover
        raise exc
    mensaje = _mensaje_validacion(request.method, request.url.path)
    # Solo se devuelven los nombres de los campos, nunca los valores enviados.
    campos = sorted({".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()})
    return JSONResponse(
        status_code=422,
        content={"codigo": "DATOS_INVALIDOS", "mensaje": mensaje, "campos": campos},
    )


def _data_error_handler(request: Request, _exc: Exception) -> JSONResponse:
    """La base rechazó un valor (p. ej. un carácter nulo en un texto): es un dato inválido,
    no una falla del servidor."""
    return JSONResponse(
        status_code=422,
        content={
            "codigo": "DATOS_INVALIDOS",
            "mensaje": _mensaje_validacion(request.method, request.url.path),
            "campos": [],
        },
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(DataError, _data_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
