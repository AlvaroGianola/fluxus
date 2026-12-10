"""Escaneo ZAP: crea un usuario sintético y deja el OpenAPI y un token para atacar la API.

Solo APP_ENV=zap (scripts/zap.sh, stack descartable).
"""

import json
import sys

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.clock import get_clock
from app.core.legal import TERMINOS_VERSION
from app.db import get_engine
from app.main import create_app
from app.models import EstadoUsuario, Rol, Usuario
from app.security.passwords import hash_password
from app.security.tokens import crear_access_token

if get_settings().app_env != "zap":
    sys.exit("solo corre con APP_ENV=zap")

ahora = get_clock().now()
with Session(get_engine()) as s:
    u = Usuario(
        nombre="ZAP",
        email="zap@example.com",
        password_hash=hash_password("Sintetica123"),
        fecha_registro=ahora,
        estado=EstadoUsuario.ACTIVO.value,
        intentos_fallidos=0,
        rol=Rol.ADMIN.value,
        terminos_version=TERMINOS_VERSION,
        terminos_aceptados_en=ahora,
    )
    s.add(u)
    s.commit()
    token, _ = crear_access_token(u.id, u.rol, ahora)

api = create_app().openapi()
# Con la baja o la suspensión el usuario de prueba perdería el acceso a mitad del escaneo.
api["paths"] = {
    k: v for k, v in api["paths"].items() if "/baja" not in k and "/admin/usuarios/" not in k
}
print(json.dumps({"token": token, "openapi": api}))
