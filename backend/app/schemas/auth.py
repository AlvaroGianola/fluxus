"""Esquemas de entrada y salida de /api/auth. Las reglas finas las valida el servicio."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RegistroIn(BaseModel):
    nombre: str = Field(max_length=200)
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)
    password_confirmacion: str = Field(max_length=256)
    # Fase 8: aceptar términos y política de privacidad (versión en app/core/legal.py).
    acepta_terminos: bool = False


class RegistroOut(BaseModel):
    mensaje: str
    correo_enviado: bool


class EmailIn(BaseModel):
    email: str = Field(max_length=320)


class ActivarIn(BaseModel):
    token: str = Field(min_length=1, max_length=128)


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=256)


class DesafioOut(BaseModel):
    mensaje: str
    desafio_id: uuid.UUID


class VerificarIn(BaseModel):
    desafio_id: uuid.UUID
    codigo: str = Field(min_length=1, max_length=10)


class UsuarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    email: str
    rol: str
    ultimo_login: datetime | None
    alertas_correo: bool = True
    terminos_pendientes: bool = False  # Fase 8: falta aceptar la versión vigente


class SesionOut(BaseModel):
    mensaje: str
    access_token: str
    token_type: str = "bearer"  # noqa: S105 (es el tipo de token, no un secreto)
    expira_en: int
    usuario: UsuarioOut


class MensajeOut(BaseModel):
    mensaje: str


class DesafioIn(BaseModel):
    desafio_id: uuid.UUID


class RestablecerIn(BaseModel):
    token: str = Field(min_length=1, max_length=128)
    password: str = Field(max_length=256)
    password_confirmacion: str = Field(max_length=256)


class CambiarPasswordIn(BaseModel):
    actual: str = Field(max_length=256)
    nueva: str = Field(max_length=256)
    confirmacion: str = Field(max_length=256)


class PerfilIn(BaseModel):
    nombre: str | None = Field(default=None, max_length=200)
    alertas_correo: bool | None = None  # Fase 5: alertas ALTA/CRITICA por correo


class PerfilOut(BaseModel):
    mensaje: str
    usuario: UsuarioOut


# ------------------------------------------------------------------ Fase 8
class TerminosIn(BaseModel):
    version: str = Field(min_length=1, max_length=20)


class BajaSolicitarIn(BaseModel):  # CU-15 paso 5
    password: str = Field(max_length=256)


class BajaDesafioIn(BaseModel):
    desafio_id: uuid.UUID


class BajaConfirmarIn(BaseModel):  # CU-15 paso 8
    desafio_id: uuid.UUID
    codigo: str = Field(min_length=1, max_length=10)
