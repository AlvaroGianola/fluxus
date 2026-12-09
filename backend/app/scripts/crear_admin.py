"""Promueve a ADMIN a un usuario ACTIVO que ya existe (Fase 9, ADR-0019).

No crea cuentas ni toca contraseñas: el administrador se registra como cualquiera
(registro + activación + 2FA) y después se lo promueve desde el servidor. Queda auditado.

Uso: python -m app.scripts.crear_admin --email persona@ejemplo.com
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_clock
from app.db import get_engine
from app.models import EstadoUsuario, Rol, Usuario
from app.services.auditoria import auditar


def promover(session: Session, email: str) -> tuple[int, str]:
    """Devuelve (código de salida, mensaje)."""
    u = session.scalar(select(Usuario).where(Usuario.email == email.strip().lower()))
    if u is None:
        return 1, "No hay ningún usuario con ese email."
    if u.estado != EstadoUsuario.ACTIVO.value:
        return 1, f"El usuario no está activo (estado: {u.estado})."
    if u.rol == Rol.ADMIN.value:
        return 0, "El usuario ya era administrador."
    if u.rol != Rol.USUARIO.value:
        return 1, f"No se puede promover una cuenta con rol {u.rol}."
    u.rol = Rol.ADMIN.value
    auditar(
        session,
        accion="ROL_ADMIN_OTORGADO",
        entidad="usuario",
        entidad_id=u.id,
        usuario_id=None,
        ahora=get_clock().now(),
        ip=None,
        detalle={"rol": u.rol},
    )
    session.commit()
    return 0, "Listo: el usuario ahora es administrador."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True)
    args = parser.parse_args(argv)
    with Session(get_engine()) as s:
        codigo, mensaje = promover(s, args.email)
    print(mensaje, file=sys.stderr if codigo else sys.stdout)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
