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
from app.models.proyeccion import (
    Alerta,
    EstadoAlerta,
    ModeloPredictivo,
    Notificacion,
    ProyeccionMensual,
    Severidad,
    TipoAlerta,
    TipoModelo,
)
from app.models.usuario import EstadoUsuario, Rol, Usuario

__all__ = [
    "MONEDAS",
    "Alerta",
    "Auditoria",
    "Categoria",
    "CategorizacionAutomatica",
    "CodigoOtp",
    "Cuenta",
    "EstadoAlerta",
    "EstadoMovimiento",
    "EstadoUsuario",
    "ModeloPredictivo",
    "Movimiento",
    "Notificacion",
    "OrigenCategoria",
    "OrigenMovimiento",
    "ProyeccionMensual",
    "ReglaCategorizacion",
    "Rol",
    "SaldoCuenta",
    "SesionRefresh",
    "Severidad",
    "TipoAlerta",
    "TipoCuenta",
    "TipoModelo",
    "TipoMovimiento",
    "TokenVerificacion",
    "Usuario",
]
