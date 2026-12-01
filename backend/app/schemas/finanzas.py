"""Esquemas de cuentas, movimientos, histórico y balances.

Los montos salen como texto ("1234.50") para no perder precisión en JSON. Al entrar
se aceptan número o texto y los valida el servicio (mensajes del TP).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr

# Estrictos: un booleano no se convierte en 1 ni en "True".
MontoIn = StrictStr | StrictInt | StrictFloat


class SaldoOut(BaseModel):
    moneda: str
    saldo: Decimal


# ------------------------------------------------------------------ cuentas
class CuentaIn(BaseModel):
    alias: str = Field(max_length=200)
    tipo: str = Field(max_length=30)
    moneda: str = Field(max_length=10)
    es_principal: bool = False
    saldo_inicial: MontoIn | None = None


class CuentaPatch(BaseModel):
    alias: str | None = Field(default=None, max_length=200)
    es_principal: bool | None = None


class CuentaOut(BaseModel):
    id: uuid.UUID
    alias: str
    tipo: str
    moneda: str
    es_principal: bool
    activa: bool
    saldos: list[SaldoOut]


class CuentaRespuesta(BaseModel):
    mensaje: str
    cuenta: CuentaOut


class CategoriaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    descripcion: str | None
    color: str | None
    es_sistema: bool


# ------------------------------------------------------------------ movimientos
class MovimientoIn(BaseModel):
    tipo: str = Field(max_length=20)
    cuenta_id: uuid.UUID
    monto: MontoIn
    moneda: str | None = Field(default=None, max_length=10)
    descripcion: str | None = Field(default=None, max_length=500)
    categoria_id: uuid.UUID | None = None
    fecha: datetime | None = None
    confirmar_retroactivo: bool = False


class MovimientoPatch(BaseModel):
    tipo: str | None = Field(default=None, max_length=20)
    cuenta_id: uuid.UUID | None = None
    monto: MontoIn | None = None
    moneda: str | None = Field(default=None, max_length=10)
    descripcion: str | None = Field(default=None, max_length=500)
    fecha: datetime | None = None
    categoria_id: uuid.UUID | None = None


class MovimientoOut(BaseModel):
    id: uuid.UUID
    tipo: str
    monto: Decimal
    moneda: str
    fecha: datetime
    descripcion: str | None
    cuenta_id: uuid.UUID
    cuenta_alias: str
    categoria_id: uuid.UUID | None
    categoria_nombre: str | None
    categoria_origen: str | None = None
    categoria_confianza: Decimal | None = None
    origen: str
    estado: str
    creado: datetime
    actualizado: datetime


class RegistroMovimientoOut(BaseModel):
    mensaje: str
    advertencia: str | None
    saldo_resultante: Decimal
    movimiento: MovimientoOut


class MovimientoRespuesta(BaseModel):
    mensaje: str
    movimiento: MovimientoOut


class TotalesOut(BaseModel):
    moneda: str
    ingresos: Decimal
    gastos: Decimal
    neto: Decimal


class HistoricoOut(BaseModel):
    items: list[MovimientoOut]
    total: int
    limite: int
    desplazamiento: int
    totales: list[TotalesOut]
    mensaje: str | None = None


class FiltrosBase(BaseModel):
    desde: date | None = None
    hasta: date | None = None
    tipo: str | None = Field(default=None, max_length=20)
    cuenta_id: uuid.UUID | None = None
    categoria_id: uuid.UUID | None = None
    moneda: str | None = Field(default=None, max_length=10)
    q: str | None = Field(default=None, max_length=100)


class FiltrosQuery(FiltrosBase):
    limite: int = Field(default=50, ge=1, le=100)
    desplazamiento: int = Field(default=0, ge=0)


# ------------------------------------------------------------------ resumen (dashboard)
class CategoriaGastoOut(BaseModel):
    categoria_id: uuid.UUID | None
    nombre: str
    color: str | None
    total: Decimal
    porcentaje: Decimal


class PuntoSaldoOut(BaseModel):
    fecha: date
    saldo: Decimal


class ResumenOut(BaseModel):
    moneda: str
    monedas: list[str]
    saldo_actual: Decimal
    ingresos_mes: Decimal
    gastos_mes: Decimal
    neto_mes: Decimal
    gastos_por_categoria: list[CategoriaGastoOut]
    evolucion: list[PuntoSaldoOut]
    recientes: list[MovimientoOut]


# ------------------------------------------------------------------ balances
class BalanceCuentaOut(BaseModel):
    cuenta_id: uuid.UUID
    alias: str
    tipo: str
    es_principal: bool
    saldos: list[SaldoOut]


class BalanceOut(BaseModel):
    por_moneda: list[SaldoOut]
    por_cuenta: list[BalanceCuentaOut]


# ------------------------------------------------------------------ importación (CU-19)
class FilaImportOut(BaseModel):
    numero: int
    estado: str  # VALIDA | DUPLICADO | ERROR
    fecha: date | None
    tipo: str | None
    monto: Decimal | None
    moneda: str | None
    descripcion: str | None
    cuenta_alias: str | None
    categoria_nombre: str | None
    categoria_metodo: str | None = None
    errores: list[str]
    avisos: list[str]


class VistaImportOut(BaseModel):
    columnas: dict[str, str]
    total: int
    validas: int
    con_error: int
    duplicadas: int
    filas: list[FilaImportOut]


class ImportarOut(BaseModel):
    mensaje: str
    lote: uuid.UUID
    cantidad: int


class LoteOut(BaseModel):
    lote: uuid.UUID
    cantidad: int
    creado: datetime


# ------------------------------------------------------------------ categorización (CU-05)
class CondicionesIn(BaseModel):
    palabras: list[str] = Field(max_length=20)
    coincidir: str = "alguna"
    monto_min: MontoIn | None = None
    monto_max: MontoIn | None = None


class ReglaIn(BaseModel):
    nombre: str = Field(max_length=200)
    descripcion: str | None = Field(default=None, max_length=1000)
    condiciones: CondicionesIn
    categoria_id: uuid.UUID
    prioridad: int = 100
    activa: bool = True


class ReglaPatch(BaseModel):
    nombre: str | None = Field(default=None, max_length=200)
    descripcion: str | None = Field(default=None, max_length=1000)
    condiciones: CondicionesIn | None = None
    categoria_id: uuid.UUID | None = None
    prioridad: int | None = None
    activa: bool | None = None


class ReglaOut(BaseModel):
    id: uuid.UUID
    nombre: str
    descripcion: str | None
    condiciones: dict
    categoria_id: uuid.UUID
    categoria_nombre: str
    prioridad: int
    activa: bool


class ReglaRespuesta(BaseModel):
    mensaje: str
    regla: ReglaOut


class SugerenciaIn(BaseModel):
    descripcion: str = Field(max_length=500)
    monto: MontoIn | None = None


class SugerenciaOut(BaseModel):
    categoria_id: uuid.UUID
    categoria_nombre: str
    metodo: str
    confianza: Decimal


class MetricasModeloOut(BaseModel):
    estado: str
    version: str | None
    entrenado: str | None
    umbral: float
    precision_no_vistos: float | None
    precision_vistos: float | None


class MetricasUsoOut(BaseModel):
    gastos: int
    por_origen: dict[str, int]
    automaticos: int
    sugerencias_evaluadas: int
    sugerencias_corregidas: int
    precision_observada: float | None


class MetricasOut(BaseModel):
    modelo: MetricasModeloOut
    uso: MetricasUsoOut
