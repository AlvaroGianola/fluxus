"""Hash de contraseñas con argon2id y política del CU-12."""

import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()  # argon2id con los parámetros recomendados por la librería

MIN_LEN = 8
MAX_LEN = 128  # evita hashear entradas gigantes

# Hash fijo para verificar cuando el correo no existe: iguala el tiempo de respuesta
# y no deja adivinar qué correos están registrados.
_DUMMY_HASH = _hasher.hash("contraseña-de-relleno-para-tiempo-constante")


def cumple_politica(password: str) -> bool:
    """CU-12: mínimo 8 caracteres, con mayúsculas, minúsculas y al menos un número."""
    return (
        MIN_LEN <= len(password) <= MAX_LEN
        and re.search(r"[a-zñáéíóú]", password) is not None
        and re.search(r"[A-ZÑÁÉÍÓÚ]", password) is not None
        and re.search(r"\d", password) is not None
    )


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Siempre hace el trabajo de argon2, exista o no el hash."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and bool(password_hash)
    except (VerificationError, InvalidHashError):
        return False
