"""Endpoints de salud: liveness (sin base) y readiness (con base)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.core.legal import TERMINOS_VERSION
from app.db import get_engine
from app.services.categorizacion import estado_modelo

router = APIRouter(tags=["health"])
log = logging.getLogger(__name__)


@router.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health")
def health(engine: Annotated[Engine, Depends(get_engine)]) -> JSONResponse:
    version = get_settings().app_version
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.warning("health: la base de datos no responde")
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "db": "error", "version": version},
        )
    # El modelo NLP es opcional: sin él la app funciona y los gastos quedan en "Otros".
    return JSONResponse(
        content={"status": "ok", "db": "ok", "nlp": estado_modelo(), "version": version}
    )


@router.get("/config")
def config_publica() -> dict[str, object]:
    """Configuración pública para el frontend (Fase 9): si el registro está abierto."""

    return {
        "registro_abierto": get_settings().registro_abierto,
        "terminos_version": TERMINOS_VERSION,
    }
