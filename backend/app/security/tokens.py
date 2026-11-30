"""Tokens: JWT de acceso, tokens opacos (activación, refresh) y códigos OTP."""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt

from app.config import get_settings

ALGORITMO = "HS256"
OTP_DIGITOS = 6


# --- Tokens opacos (enlace de activación, refresh) ---
def nuevo_token_opaco() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256: alcanza para tokens aleatorios de 256 bits."""
    return hashlib.sha256(token.encode()).hexdigest()


# --- OTP ---
def nuevo_codigo_otp() -> str:
    return f"{secrets.randbelow(10**OTP_DIGITOS):0{OTP_DIGITOS}d}"


def hash_otp(codigo: str, desafio_id: uuid.UUID) -> str:
    """HMAC con clave del servidor: sin la clave, el hash no sirve para adivinar el código."""
    clave = get_settings().otp_secret.get_secret_value().encode()
    return hmac.new(clave, f"{desafio_id}:{codigo}".encode(), hashlib.sha256).hexdigest()


def otp_coincide(codigo: str, desafio_id: uuid.UUID, codigo_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(codigo, desafio_id), codigo_hash)


# --- JWT de acceso ---
@dataclass(frozen=True)
class AccessClaims:
    usuario_id: uuid.UUID
    rol: str
    expira: datetime


class TokenInvalido(Exception):
    pass


def crear_access_token(usuario_id: uuid.UUID, rol: str, ahora: datetime) -> tuple[str, int]:
    """Devuelve (token, segundos de vida)."""
    vida = timedelta(minutes=get_settings().jwt_access_minutes)
    payload = {
        "sub": str(usuario_id),
        "rol": rol,
        "typ": "access",
        "iat": int(ahora.timestamp()),
        "exp": int((ahora + vida).timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(payload, get_settings().jwt_secret.get_secret_value(), ALGORITMO)
    return token, int(vida.total_seconds())


def decodificar_access_token(token: str, ahora: datetime) -> AccessClaims:
    """Valida firma y tipo con PyJWT; el vencimiento contra el reloj inyectable."""
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITMO],
            options={"verify_exp": False, "verify_iat": False, "require": ["exp", "sub"]},
        )
        if payload.get("typ") != "access":
            raise TokenInvalido("tipo de token incorrecto")
        if int(payload["exp"]) <= int(ahora.timestamp()):
            raise TokenInvalido("token vencido")
        return AccessClaims(
            usuario_id=uuid.UUID(payload["sub"]),
            rol=str(payload.get("rol", "")),
            expira=datetime.fromtimestamp(int(payload["exp"]), tz=ahora.tzinfo),
        )
    except (jwt.PyJWTError, ValueError, KeyError) as e:
        raise TokenInvalido(str(e)) from e
