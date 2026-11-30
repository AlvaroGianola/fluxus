"""CU-04 — Actualizar balance.

El saldo se guarda por (cuenta, moneda) y se modifica con un único UPSERT atómico:
`saldo = saldo + delta`. Postgres bloquea la fila durante la transacción, así dos
movimientos simultáneos sobre la misma cuenta no se pisan. Siempre se llama dentro de
la misma transacción que crea, modifica o borra el movimiento: si algo falla, el
rollback deshace todo (sin cambios parciales).
"""

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Movimiento, SaldoCuenta, TipoMovimiento


def impacto(tipo: str, monto: Decimal) -> Decimal:
    """Efecto de un movimiento sobre el saldo: suma si es ingreso, resta si es gasto."""
    if tipo == TipoMovimiento.GASTO:
        return -monto
    return monto  # INGRESO y AJUSTE (el ajuste ya trae su signo)


def aplicar(session: Session, cuenta_id: uuid.UUID, moneda: str, delta: Decimal) -> Decimal:
    """Suma `delta` al saldo de la cuenta en esa moneda y devuelve el saldo nuevo."""
    stmt = insert(SaldoCuenta).values(cuenta_id=cuenta_id, moneda=moneda, saldo=delta)
    stmt = stmt.on_conflict_do_update(
        index_elements=[SaldoCuenta.cuenta_id, SaldoCuenta.moneda],
        set_={"saldo": SaldoCuenta.saldo + stmt.excluded.saldo},
    ).returning(SaldoCuenta.saldo)
    return session.execute(stmt).scalar_one()


def recalcular_desde_movimientos(session: Session, cuenta_id: uuid.UUID) -> dict[str, Decimal]:
    """Saldo esperado según la suma de movimientos (para verificar consistencia)."""
    filas = session.execute(
        select(Movimiento.tipo, Movimiento.moneda, func.sum(Movimiento.monto))
        .where(Movimiento.cuenta_id == cuenta_id)
        .group_by(Movimiento.tipo, Movimiento.moneda)
    ).all()
    total: dict[str, Decimal] = {}
    for tipo, moneda, suma in filas:
        total[moneda] = total.get(moneda, Decimal("0")) + impacto(tipo, suma)
    return total
