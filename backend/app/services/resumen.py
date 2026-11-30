"""Resumen del dashboard (CU-10 + parte de CU-08), en una moneda y sin conversión.

- saldo actual: suma de los saldos de las cuentas activas en esa moneda.
- ingresos, gastos y neto del mes en curso (hora argentina); los ajustes no cuentan.
- gastos del mes por categoría (con el color de la categoría).
- evolución del saldo de los últimos N días, reconstruida hacia atrás desde el saldo
  actual restando el impacto de los movimientos posteriores a cada día.
- movimientos recientes (todas las monedas).
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.tiempo import a_local, inicio_del_dia
from app.models import Categoria, Cuenta, Movimiento, SaldoCuenta, TipoMovimiento
from app.services.movimientos import ORDEN_HISTORICO
from app.services.saldos import impacto

CERO = Decimal("0.00")
DIAS_EVOLUCION = 30
CANT_RECIENTES = 5


@dataclass
class CategoriaGasto:
    categoria_id: uuid.UUID | None
    nombre: str
    color: str | None
    total: Decimal
    porcentaje: Decimal


@dataclass
class PuntoSaldo:
    fecha: date
    saldo: Decimal


@dataclass
class Resumen:
    moneda: str
    saldo_actual: Decimal
    ingresos_mes: Decimal
    gastos_mes: Decimal
    gastos_por_categoria: list[CategoriaGasto] = field(default_factory=list)
    evolucion: list[PuntoSaldo] = field(default_factory=list)
    recientes: list[Movimiento] = field(default_factory=list)
    monedas: list[str] = field(default_factory=list)

    @property
    def neto_mes(self) -> Decimal:
        return self.ingresos_mes - self.gastos_mes


def _cuentas_activas(usuario_id: uuid.UUID):
    return select(Cuenta.id).where(Cuenta.usuario_id == usuario_id, Cuenta.activa.is_(True))


def consultar(session: Session, usuario_id: uuid.UUID, moneda: str, ahora: datetime) -> Resumen:
    activas = _cuentas_activas(usuario_id)
    saldo = session.scalar(
        select(func.coalesce(func.sum(SaldoCuenta.saldo), 0)).where(
            SaldoCuenta.cuenta_id.in_(activas), SaldoCuenta.moneda == moneda
        )
    )
    saldo_actual = Decimal(saldo).quantize(Decimal("0.01"))

    # Monedas con las que el usuario opera (para el selector de la barra superior).
    monedas = sorted(
        set(session.scalars(select(Cuenta.moneda).where(Cuenta.usuario_id == usuario_id)))
        | set(
            session.scalars(
                select(SaldoCuenta.moneda).where(SaldoCuenta.cuenta_id.in_(activas)).distinct()
            )
        )
    )

    # --- mes en curso ---
    hoy = a_local(ahora).date()
    inicio_mes = inicio_del_dia(hoy.replace(day=1))
    del_mes = [
        Movimiento.usuario_id == usuario_id,
        Movimiento.moneda == moneda,
        Movimiento.fecha >= inicio_mes,
    ]
    sumas = dict(
        session.execute(
            select(Movimiento.tipo, func.sum(Movimiento.monto))
            .where(*del_mes, Movimiento.tipo.in_([TipoMovimiento.INGRESO, TipoMovimiento.GASTO]))
            .group_by(Movimiento.tipo)
        ).all()
    )
    ingresos = sumas.get(TipoMovimiento.INGRESO, CERO)
    gastos = sumas.get(TipoMovimiento.GASTO, CERO)

    por_cat = session.execute(
        select(Categoria.id, Categoria.nombre, Categoria.color, func.sum(Movimiento.monto))
        .select_from(Movimiento)
        .outerjoin(Categoria, Categoria.id == Movimiento.categoria_id)
        .where(*del_mes, Movimiento.tipo == TipoMovimiento.GASTO)
        .group_by(Categoria.id, Categoria.nombre, Categoria.color)
        .order_by(func.sum(Movimiento.monto).desc())
    ).all()
    categorias = [
        CategoriaGasto(
            categoria_id=cid,
            nombre=nombre or "Sin categoría",
            color=color,
            total=total,
            porcentaje=(total * 100 / gastos).quantize(Decimal("0.1")) if gastos else CERO,
        )
        for cid, nombre, color, total in por_cat
    ]

    # --- evolución: saldo al cierre de cada uno de los últimos N días ---
    primer_dia = hoy - timedelta(days=DIAS_EVOLUCION - 1)
    posteriores = session.execute(
        select(Movimiento.fecha, Movimiento.tipo, Movimiento.monto).where(
            Movimiento.usuario_id == usuario_id,
            Movimiento.moneda == moneda,
            Movimiento.cuenta_id.in_(activas),
            Movimiento.fecha >= inicio_del_dia(primer_dia + timedelta(days=1)),
        )
    ).all()
    evolucion: list[PuntoSaldo] = []
    for i in range(DIAS_EVOLUCION):
        dia = primer_dia + timedelta(days=i)
        fin_dia = inicio_del_dia(dia + timedelta(days=1))
        despues = sum((impacto(t, m) for f, t, m in posteriores if f >= fin_dia), CERO)
        evolucion.append(PuntoSaldo(dia, saldo_actual - despues))

    recientes = list(
        session.scalars(
            select(Movimiento)
            .options(joinedload(Movimiento.cuenta), joinedload(Movimiento.categoria))
            .where(Movimiento.usuario_id == usuario_id)
            .order_by(*ORDEN_HISTORICO)
            .limit(CANT_RECIENTES)
        )
    )

    return Resumen(
        moneda=moneda,
        saldo_actual=saldo_actual,
        ingresos_mes=ingresos,
        gastos_mes=gastos,
        gastos_por_categoria=categorias,
        evolucion=evolucion,
        recientes=recientes,
        monedas=monedas,
    )
