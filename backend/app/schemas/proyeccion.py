"""Esquemas de proyección (CU-09), precisión (H0011), alertas (CU-06) y notificaciones."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class MesProyectadoOut(BaseModel):
    mes: str
    saldo_inicial: Decimal
    saldo_final: Decimal
    inferior: Decimal
    superior: Decimal


class PuntoProyectadoOut(BaseModel):
    fecha: date
    saldo: Decimal
    inferior: Decimal
    superior: Decimal


class RecurrenteOut(BaseModel):
    descripcion: str
    tipo: str
    monto: Decimal
    dia: int


class ProyeccionOut(BaseModel):
    moneda: str
    saldo_actual: Decimal
    cierre_mes: MesProyectadoOut | None
    meses: list[MesProyectadoOut]  # [0] = este mes; [1], [3] y [6] = 1, 3 y 6 meses
    serie: list[PuntoProyectadoOut]
    recurrentes: list[RecurrenteOut]
    neto_recurrente_mensual: Decimal
    neto_variable_mensual: Decimal
    meses_historial: int
    parcial: bool
    confianza: Decimal
    fecha_quiebre: date | None
    dias_hasta_quiebre: int | None
    sin_datos: bool
    mensaje: str | None
    aviso: str
    modelo: str


class ErrorMesOut(BaseModel):
    mes: str
    proyectado: Decimal
    real: Decimal
    error: Decimal
    meses_historial: int


class PrecisionOut(BaseModel):
    moneda: str
    meses_evaluados: int
    mae: Decimal | None
    mape: Decimal | None
    wape: Decimal | None
    umbral_mape: Decimal
    detalle: list[ErrorMesOut]
    mensaje: str | None


class AlertaOut(BaseModel):
    id: uuid.UUID
    tipo: str
    severidad: str
    titulo: str
    mensaje: str
    estado: str
    moneda: str | None
    datos: dict[str, Any] | None
    fecha_creacion: datetime
    fecha_lectura: datetime | None
    fecha_resolucion: datetime | None


class AlertasOut(BaseModel):
    items: list[AlertaOut]
    vigentes: int
    no_leidas: int
    nivel_riesgo: str  # BAJO | MEDIO | ALTO (CU-08)


class NotificacionOut(BaseModel):
    id: uuid.UUID
    tipo: str
    titulo: str
    mensaje: str
    data: dict[str, Any] | None
    fecha_creacion: datetime
    leida: bool


class NotificacionesOut(BaseModel):
    items: list[NotificacionOut]
    no_leidas: int
