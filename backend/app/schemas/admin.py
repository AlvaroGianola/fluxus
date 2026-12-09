"""Esquemas del panel de administración (Fase 9). Ningún dato financiero."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class UsuariosMetricas(BaseModel):
    total: int
    por_estado: dict[str, int]
    registros_7d: int
    registros_30d: int
    activos_7d: int
    activos_30d: int
    cerca_de_cuota: int


class MetricasOut(BaseModel):
    usuarios: UsuariosMetricas
    totales: dict[str, int]
    cuotas: dict[str, int]
    base_bytes: int | None
    registro_abierto: bool


class UsuarioAdminOut(BaseModel):
    id: uuid.UUID
    nombre: str
    email: str
    rol: str
    estado: str
    fecha_registro: datetime
    ultimo_login: datetime | None
    cuentas: int
    movimientos: int
    reglas: int
    escenarios: int


class UsuariosPaginaOut(BaseModel):
    items: list[UsuarioAdminOut]
    total: int
    limite: int
    desplazamiento: int


class AccionAdminOut(BaseModel):
    mensaje: str
    estado: str
