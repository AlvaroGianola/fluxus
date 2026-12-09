"""Panel de administración (Fase 9, ADR-0019). Solo rol ADMIN.

Métricas agregadas y gestión de cuentas (suspender y reactivar). Nunca expone montos,
descripciones, cuentas ni ningún otro dato financiero de los usuarios.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import AdminActual, ClockDep, MailerDep, SessionDep, client_ip
from app.core import mensajes
from app.core.rate_limit import LIMITE_ADMIN, limiter
from app.models import EstadoUsuario
from app.schemas.admin import AccionAdminOut, MetricasOut, UsuariosPaginaOut
from app.services import admin as svc

router = APIRouter(prefix="/admin", tags=["administración"])

ESTADOS = "|".join(e.value for e in EstadoUsuario)


@router.get("/metricas", response_model=MetricasOut)
@limiter.limit(LIMITE_ADMIN)
def metricas(
    request: Request, admin: AdminActual, session: SessionDep, clock: ClockDep
) -> MetricasOut:
    return MetricasOut.model_validate(svc.metricas(session, clock.now()))


@router.get("/usuarios", response_model=UsuariosPaginaOut)
@limiter.limit(LIMITE_ADMIN)
def usuarios(
    request: Request,
    admin: AdminActual,
    session: SessionDep,
    q: Annotated[str | None, Query(max_length=100)] = None,
    estado: Annotated[str | None, Query(pattern=f"^({ESTADOS})$")] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> UsuariosPaginaOut:
    pagina = svc.listar(session, q=q, estado=estado, limite=limite, desplazamiento=desplazamiento)
    return UsuariosPaginaOut.model_validate(
        {
            "items": pagina.items,
            "total": pagina.total,
            "limite": limite,
            "desplazamiento": desplazamiento,
        }
    )


@router.post("/usuarios/{usuario_id}/suspender", response_model=AccionAdminOut)
@limiter.limit(LIMITE_ADMIN)
def suspender(
    request: Request,
    usuario_id: uuid.UUID,
    admin: AdminActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> AccionAdminOut:
    u = svc.suspender(
        session,
        admin=admin,
        usuario_id=usuario_id,
        ahora=clock.now(),
        mailer=mailer,
        ip=client_ip(request),
    )
    return AccionAdminOut(mensaje=mensajes.ADMIN_SUSPENDIDO, estado=u.estado)


@router.post("/usuarios/{usuario_id}/reactivar", response_model=AccionAdminOut)
@limiter.limit(LIMITE_ADMIN)
def reactivar(
    request: Request,
    usuario_id: uuid.UUID,
    admin: AdminActual,
    session: SessionDep,
    clock: ClockDep,
    mailer: MailerDep,
) -> AccionAdminOut:
    u = svc.reactivar(
        session,
        admin=admin,
        usuario_id=usuario_id,
        ahora=clock.now(),
        mailer=mailer,
        ip=client_ip(request),
    )
    return AccionAdminOut(mensaje=mensajes.ADMIN_REACTIVADO, estado=u.estado)
