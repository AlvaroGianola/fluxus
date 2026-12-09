"""Fase 9: crea el administrador SINTÉTICO de las pruebas E2E (solo APP_ENV=e2e).

Lo corren scripts/e2e.sh y scripts/e2e.ps1 dentro del contenedor de la API:
    docker compose ... exec -T -e E2E_ADMIN_EMAIL -e E2E_ADMIN_PASSWORD api python - < este archivo
Crea el usuario ya activo (sin pasar por el correo); después se lo promueve con el script
real, app.scripts.crear_admin, que así también queda probado.
"""

import os
import sys

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.clock import get_clock
from app.core.legal import TERMINOS_VERSION
from app.db import get_engine
from app.models import EstadoUsuario, Rol, Usuario
from app.security.passwords import hash_password

if get_settings().app_env != "e2e":
    sys.exit("preparar_admin solo corre con APP_ENV=e2e")

ahora = get_clock().now()
with Session(get_engine()) as s:
    s.add(
        Usuario(
            nombre="Admin E2E",
            email=os.environ["E2E_ADMIN_EMAIL"],
            password_hash=hash_password(os.environ["E2E_ADMIN_PASSWORD"]),
            fecha_registro=ahora,
            estado=EstadoUsuario.ACTIVO.value,
            intentos_fallidos=0,
            rol=Rol.USUARIO.value,
            terminos_version=TERMINOS_VERSION,
            terminos_aceptados_en=ahora,
        )
    )
    s.commit()
