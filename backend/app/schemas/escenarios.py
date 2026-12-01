"""Esquemas del simulador what-if (CU-07 · H0014, H0015)."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

Moneda = Literal["ARS", "USD", "EUR"]
TipoSimulado = Literal["EGRESO", "INGRESO"]
Monto = Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=2)]

MAX_CUOTAS = 24
MAX_MOVIMIENTOS = 30
MAX_MODIFICACIONES = 10


class MovimientoSimuladoIn(BaseModel):
    fecha: date
    monto: Monto  # total; con cuotas se reparte en partes iguales
    tipo: TipoSimulado = "EGRESO"
    descripcion: str | None = Field(None, max_length=200)
    categoria_id: uuid.UUID | None = None
    cuotas: int = Field(1, ge=1, le=MAX_CUOTAS)


class ModificacionIn(BaseModel):
    """Cambiar el monto mensual de un compromiso recurrente detectado (0 = darlo de baja)."""

    recurrente: str = Field(min_length=1, max_length=255)
    nuevo_monto: Annotated[Decimal, Field(ge=0, max_digits=15, decimal_places=2)]


class SimulacionIn(BaseModel):
    """Formulario "Nuevo gasto simulado" (CU-07 paso 2)."""

    nombre: str | None = Field(None, max_length=100)
    monto: Monto
    moneda: Moneda = "ARS"
    fecha: date
    tipo: TipoSimulado = "EGRESO"
    categoria_id: uuid.UUID | None = None
    cuotas: int = Field(1, ge=1, le=MAX_CUOTAS)


class EscenarioIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    descripcion: str | None = Field(None, max_length=1000)
    moneda: Moneda = "ARS"
    movimientos: list[MovimientoSimuladoIn] = Field(
        default_factory=list, max_length=MAX_MOVIMIENTOS
    )
    modificaciones: list[ModificacionIn] = Field(
        default_factory=list, max_length=MAX_MODIFICACIONES
    )

    @model_validator(mode="after")
    def _no_vacio(self) -> "EscenarioIn":
        if not self.movimientos and not self.modificaciones:
            raise ValueError("el escenario necesita al menos un movimiento")
        return self


class EscenarioPatch(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=100)
    descripcion: str | None = Field(None, max_length=1000)
    moneda: Moneda | None = None
    movimientos: list[MovimientoSimuladoIn] | None = Field(None, max_length=MAX_MOVIMIENTOS)
    modificaciones: list[ModificacionIn] | None = Field(None, max_length=MAX_MODIFICACIONES)


# ------------------------------------------------------------------ salida
class MetricasOut(BaseModel):
    saldo_minimo: Decimal
    fecha_minimo: date
    saldo_final: Decimal
    fecha_quiebre: date | None
    riesgo: str


class ImpactoMesOut(BaseModel):
    mes: str
    saldo_base: Decimal
    saldo_escenario: Decimal
    diferencia: Decimal
    movimientos: Decimal


class PuntoComparadoOut(BaseModel):
    fecha: date
    base: Decimal
    escenario: Decimal
    inferior: Decimal
    superior: Decimal


class ResultadoOut(BaseModel):
    moneda: str
    saldo_actual: Decimal
    mes_referencia: str
    saldo_base_referencia: Decimal
    saldo_proyectado: Decimal  # "saldo proyectado luego del gasto"
    variacion: Decimal
    variacion_pct: Decimal | None
    total: Decimal
    riesgo: str
    mensaje_riesgo: str
    escenario: MetricasOut
    base: MetricasOut
    meses: list[ImpactoMesOut]
    serie: list[PuntoComparadoOut]
    considerados: int
    fuera_de_horizonte: int
    horizonte_hasta: date
    parcial: bool
    mensaje: str | None
    avisos: list[str]
    aviso: str


class MovimientoSimuladoOut(BaseModel):
    id: uuid.UUID
    fecha: date
    descripcion: str | None
    monto: Decimal
    tipo: str
    es_modificacion: bool
    categoria_id: uuid.UUID | None


class EscenarioOut(BaseModel):
    id: uuid.UUID
    nombre: str
    descripcion: str | None
    moneda: str
    estado: str
    fecha_creacion: datetime
    fecha_ejecucion: datetime | None
    resultado: dict[str, Any] | None  # foto del último cálculo
    movimientos: list[MovimientoSimuladoOut]


class EscenarioDetalleOut(EscenarioOut):
    calculo: ResultadoOut  # recalculado con los datos de hoy


class EscenariosOut(BaseModel):
    items: list[EscenarioOut]


class SimulacionOut(BaseModel):
    escenario: EscenarioOut
    resultado: ResultadoOut


class MesSaldoOut(BaseModel):
    mes: str
    saldo: Decimal


class ComparadoOut(BaseModel):
    id: uuid.UUID
    nombre: str
    estado: str
    metricas: MetricasOut
    diferencia_minimo: Decimal  # contra la base
    diferencia_final: Decimal
    total: Decimal
    meses: list[MesSaldoOut]
    recomendado: bool


class ComparacionOut(BaseModel):
    moneda: str
    base: MetricasOut
    base_meses: list[MesSaldoOut]
    escenarios: list[ComparadoOut]
    recomendado_id: uuid.UUID | None
    mensaje: str
    aviso: str
