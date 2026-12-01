"""Perfil del usuario autenticado: consultar (/me) y editar el nombre (CU-18)."""

from fastapi import APIRouter, Request

from app.api.deps import ClockDep, SessionDep, UsuarioActual, client_ip
from app.core import mensajes
from app.schemas.auth import PerfilIn, PerfilOut, UsuarioOut
from app.services import auth as svc

router = APIRouter(tags=["usuario"])


@router.get("/me", response_model=UsuarioOut)
def me(usuario: UsuarioActual) -> UsuarioOut:
    return UsuarioOut.model_validate(usuario)


@router.patch("/me", response_model=PerfilOut)
def actualizar_perfil(
    request: Request, datos: PerfilIn, usuario: UsuarioActual, session: SessionDep, clock: ClockDep
) -> PerfilOut:
    """CU-18 (agregado): nombre y preferencia de alertas por correo."""
    u = svc.actualizar_perfil(
        session,
        usuario=usuario,
        nombre=datos.nombre,
        alertas_correo=datos.alertas_correo,
        ahora=clock.now(),
        ip=client_ip(request),
    )
    return PerfilOut(mensaje=mensajes.PERFIL_ACTUALIZADO, usuario=UsuarioOut.model_validate(u))
