"""Dependencias comunes de los endpoints de la app."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.clock import Clock, get_clock
from app.db import get_session
from app.email.mailer import Mailer, get_mailer
from app.models import Rol, Usuario
from app.security.deps import require_roles

SessionDep = Annotated[Session, Depends(get_session)]
ClockDep = Annotated[Clock, Depends(get_clock)]
MailerDep = Annotated[Mailer, Depends(get_mailer)]
# Toda la funcionalidad financiera: usuarios, la cuenta demo y los administradores.
UsuarioActual = Annotated[Usuario, Depends(require_roles(Rol.USUARIO, Rol.DEMO, Rol.ADMIN))]
# Fase 9: administración de usuarios.
AdminActual = Annotated[Usuario, Depends(require_roles(Rol.ADMIN))]


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
