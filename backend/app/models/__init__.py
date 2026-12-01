"""Modelos SQLAlchemy. Importarlos acá los registra en Base.metadata (lo usa Alembic)."""

from app.models.auditoria import Auditoria
from app.models.auth import CodigoOtp, SesionRefresh, TokenVerificacion
from app.models.finanzas import (
    MONEDAS,
    Categoria,
    CategorizacionAutomatica,
    Cuenta,
    EstadoMovimiento,
    Movimiento,
    OrigenCategoria,
    OrigenMovimiento,
    ReglaCategorizacion,
    SaldoCuenta,
    TipoCuenta,
    TipoMovimiento,
)
from app.models.usuario import EstadoUsuario, Rol, Usuario

__all__ = [
    "MONEDAS",
    "Auditoria",
    "Categoria",
    "CategorizacionAutomatica",
    "CodigoOtp",
    "Cuenta",
    "EstadoMovimiento",
    "EstadoUsuario",
    "Movimiento",
    "OrigenCategoria",
    "OrigenMovimiento",
    "ReglaCategorizacion",
    "Rol",
    "SaldoCuenta",
    "SesionRefresh",
    "TipoCuenta",
    "TipoMovimiento",
    "TokenVerificacion",
    "Usuario",
]
