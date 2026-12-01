"""Historias de movimientos sintéticas para los tests de proyección y alertas.

Se cargan con el servicio (no por la API) para que armar el pasado no dispare alertas:
los tests controlan cuándo se evalúa.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.tiempo import TZ, a_local
from app.db import get_engine
from app.ml.proyeccion import _sumar_meses
from app.services import movimientos

Fila = tuple[str, Decimal, datetime, str]  # (tipo, monto, fecha, descripción)


def mensual(
    clock,
    *,
    meses: int,
    sueldo: float = 100000,
    alquiler: float = 40000,
    variable: float = 30000,
    variables: list[float] | None = None,
    compras: int = 6,
    dia_sueldo: int = 1,
    dia_alquiler: int = 5,
) -> list[Fila]:
    """`meses` meses cerrados antes del mes del reloj: sueldo, alquiler y `compras` gastos
    variables distintos repartidos en el mes (`variables` fija el total de cada mes)."""
    hoy = a_local(clock.now()).date()
    filas: list[Fila] = []
    for k in range(meses, 0, -1):
        m = _sumar_meses(hoy.replace(day=1), -k)

        def f(dia: int, m=m) -> datetime:
            return datetime(m.year, m.month, dia, 12, tzinfo=TZ)

        total = variables[meses - k] if variables else variable
        filas.append(("INGRESO", Decimal(str(sueldo)), f(dia_sueldo), "Sueldo"))
        filas.append(("GASTO", Decimal(str(alquiler)), f(dia_alquiler), "Alquiler"))
        monto = Decimal(str(round(total / compras, 2)))
        for i in range(compras):
            filas.append(("GASTO", monto, f(8 + 3 * i), f"Compra {k}-{i}"))
    return filas


def cargar(api, cuenta_id: str, filas: list[Fila], ahora: datetime | None = None) -> None:
    usuario_id = uuid.UUID(api.get("/me").json()["id"])
    ahora = ahora or datetime(2030, 1, 1, tzinfo=TZ)  # todas las filas quedan en el pasado
    with Session(get_engine()) as s:
        for tipo, monto, fecha, desc in filas:
            movimientos.registrar(
                s,
                usuario_id=usuario_id,
                tipo=tipo,
                cuenta_id=uuid.UUID(cuenta_id),
                monto=monto,
                moneda=None,
                descripcion=desc,
                categoria_id=None,
                fecha=fecha,
                confirmar_retroactivo=True,
                ahora=ahora,
                ip=None,
            )
