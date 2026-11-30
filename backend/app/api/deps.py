"""Dependencias comunes de los endpoints de la app."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.db import get_session
from app.models import Rol, Usuario
from app.security.deps import require_roles

SessionDep = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]
# Toda la funcionalidad financiera: usuarios normales y la cuenta demo.
UsuarioActual = Annotated[Usuario, Depends(require_roles(Rol.USUARIO, Rol.DEMO))]


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
