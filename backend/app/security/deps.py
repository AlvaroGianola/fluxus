"""Dependencias de autenticación (JWT) y autorización por rol (RBAC)."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import mensajes
from app.core.clock import Clock, get_clock
from app.core.errors import AppError
from app.db import get_session
from app.models import EstadoUsuario, Rol, Usuario
from app.security.tokens import TokenInvalido, decodificar_access_token

_bearer = HTTPBearer(auto_error=False)
_WWW = {"WWW-Authenticate": "Bearer"}


def get_current_user(
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> Usuario:
    if credenciales is None:
        raise AppError(401, "NO_AUTENTICADO", mensajes.NO_AUTENTICADO, headers=_WWW)
    try:
        claims = decodificar_access_token(credenciales.credentials, clock.now())
    except TokenInvalido as e:
        raise AppError(401, "SESION_INVALIDA", mensajes.SESION_INVALIDA, headers=_WWW) from e
    usuario = session.get(Usuario, claims.usuario_id)
    if usuario is None or usuario.estado != EstadoUsuario.ACTIVO.value:
        raise AppError(401, "SESION_INVALIDA", mensajes.SESION_INVALIDA, headers=_WWW)
    return usuario


def require_roles(*roles: Rol) -> Callable[..., Usuario]:
    """Uso: `usuario: Annotated[Usuario, Depends(require_roles(Rol.USUARIO))]`."""
    permitidos = {r.value for r in roles}

    def _dep(usuario: Annotated[Usuario, Depends(get_current_user)]) -> Usuario:
        if usuario.rol not in permitidos:
            raise AppError(403, "SIN_PERMISO", mensajes.SIN_PERMISO)
        return usuario

    return _dep


CurrentUser = Annotated[Usuario, Depends(get_current_user)]
