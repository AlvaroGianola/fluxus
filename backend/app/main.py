"""Punto de entrada de la API."""

from fastapi import FastAPI
from slowapi.errors import RateLimitExceeded

from app.api import (
    admin,
    auth,
    categorizacion,
    cuentas,
    escenarios,
    health,
    importacion,
    me,
    movimientos,
    proyeccion,
)
from app.config import get_settings
from app.core.errors import register_error_handlers
from app.core.rate_limit import limiter, rate_limit_handler
from app.logging_config import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    # La documentación interactiva solo se expone en desarrollo.
    docs = settings.is_dev
    app = FastAPI(
        title="Fluxus API",
        version=settings.app_version,
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
    register_error_handlers(app)

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(cuentas.router, prefix="/api")
    # importación antes que movimientos: /movimientos/plantilla no debe tomarse como un id
    app.include_router(importacion.router, prefix="/api")
    app.include_router(movimientos.router, prefix="/api")
    app.include_router(categorizacion.router, prefix="/api")
    app.include_router(proyeccion.router, prefix="/api")
    app.include_router(escenarios.router, prefix="/api")
    return app


app = create_app()
