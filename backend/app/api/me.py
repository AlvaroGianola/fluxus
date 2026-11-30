"""Perfil del usuario autenticado."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import Rol, Usuario
from app.schemas.auth import UsuarioOut
from app.security.deps import require_roles

router = APIRouter(tags=["usuario"])


@router.get("/me", response_model=UsuarioOut)
def me(usuario: Annotated[Usuario, Depends(require_roles(Rol.USUARIO, Rol.DEMO))]) -> UsuarioOut:
    return UsuarioOut.model_validate(usuario)
