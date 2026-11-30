"""CU-10 — Consultar balance: por cuenta, por moneda y consolidado (sin conversión)."""

import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Cuenta
from app.services import cuentas


@dataclass
class SaldoMoneda:
    moneda: str
    saldo: Decimal


@dataclass
class BalanceCuenta:
    cuenta: Cuenta
    saldos: list[SaldoMoneda]


@dataclass
class Balance:
    por_moneda: list[SaldoMoneda] = field(default_factory=list)
    por_cuenta: list[BalanceCuenta] = field(default_factory=list)


def saldos_de(cuenta: Cuenta) -> list[SaldoMoneda]:
    """Saldos de la cuenta; la moneda principal aparece siempre (en cero si no hay movimientos)."""
    por_moneda = {s.moneda: s.saldo for s in cuenta.saldos}
    por_moneda.setdefault(cuenta.moneda, Decimal("0.00"))
    # Primero la moneda principal, después el resto en orden alfabético.
    orden = [cuenta.moneda] + sorted(m for m in por_moneda if m != cuenta.moneda)
    return [SaldoMoneda(m, por_moneda[m]) for m in orden]


def consultar(session: Session, usuario_id: uuid.UUID) -> Balance:
    balance = Balance()
    totales: dict[str, Decimal] = {}
    for cuenta in cuentas.listar(session, usuario_id):
        lista = saldos_de(cuenta)
        balance.por_cuenta.append(BalanceCuenta(cuenta, lista))
        for s in lista:
            totales[s.moneda] = totales.get(s.moneda, Decimal("0.00")) + s.saldo
    balance.por_moneda = [SaldoMoneda(m, totales[m]) for m in sorted(totales)]
    return balance
