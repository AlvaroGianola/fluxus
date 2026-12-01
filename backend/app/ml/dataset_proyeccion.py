"""Historias financieras SINTÉTICAS para validar la proyección (H0011). Nunca datos reales.

Cada usuario sintético tiene 12 meses de:
- sueldo mensual (con aumentos cada 3–4 meses) y a veces un ingreso extra,
- alquiler y 2–4 servicios o suscripciones de monto fijo,
- gastos variables diarios (cantidad y montos al azar) con tendencia propia,
- algún gasto grande imprevisto (10 % de los meses).

Un tercio de los usuarios tiene una tendencia de gasto creciente (para que el conjunto
incluya saldos que bajan). Determinista: misma semilla, mismos datos.
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.ml.proyeccion import Flujo, _dias_del_mes, _sumar_meses

SEMILLA = 20261201
MESES = 12


@dataclass
class Historia:
    flujos: list[Flujo]
    saldo_final: Decimal
    hoy: date


def _d(x: float) -> Decimal:
    return Decimal(str(round(x, 2)))


def generar_usuario(rnd: random.Random, inicio: date, meses: int = MESES) -> Historia:
    flujos: list[Flujo] = []
    saldo_inicial = _d(rnd.uniform(50_000, 600_000))
    flujos.append(Flujo(inicio, saldo_inicial, "AJUSTE", "saldo inicial"))

    sueldo = rnd.uniform(700_000, 2_000_000)
    dia_sueldo = rnd.choice([1, 2, 3, 5])
    alquiler = sueldo * rnd.uniform(0.2, 0.35)
    fijos = [
        (nombre, rnd.uniform(8_000, 45_000), rnd.randint(5, 25))
        for nombre in rnd.sample(
            ["internet", "luz", "gas", "celular", "streaming", "gimnasio", "seguro"],
            rnd.randint(2, 4),
        )
    ]
    # Gasto variable mensual objetivo como fracción del sueldo y su tendencia.
    fraccion = rnd.uniform(0.35, 0.6)
    tendencia = rnd.uniform(0.01, 0.04) if rnd.random() < 1 / 3 else rnd.uniform(-0.01, 0.01)
    rubros = ["supermercado", "verduleria", "nafta", "farmacia", "delivery", "salida", "ropa"]

    for i in range(meses):
        m = _sumar_meses(inicio, i)
        dim = _dias_del_mes(m)
        if i and i % rnd.choice([3, 4]) == 0:
            sueldo *= rnd.uniform(1.03, 1.10)
        flujos.append(Flujo(m.replace(day=dia_sueldo), _d(sueldo), "INGRESO", "sueldo"))
        if rnd.random() < 0.15:
            extra = sueldo * rnd.uniform(0.05, 0.3)
            flujos.append(
                Flujo(m.replace(day=rnd.randint(1, dim)), _d(extra), "INGRESO", "trabajo extra")
            )
        flujos.append(Flujo(m.replace(day=min(10, dim)), _d(-alquiler), "GASTO", "alquiler"))
        for nombre, monto, dia in fijos:
            monto *= rnd.uniform(0.98, 1.04)  # pequeñas variaciones (impuestos, tarifas)
            flujos.append(Flujo(m.replace(day=min(dia, dim)), _d(-monto), "GASTO", nombre))
        objetivo = sueldo * fraccion * (1 + tendencia * i) * rnd.uniform(0.9, 1.1)
        cantidad = rnd.randint(18, 40)
        pesos = [rnd.lognormvariate(0, 0.7) for _ in range(cantidad)]
        total_pesos = sum(pesos)
        for p in pesos:
            dia = rnd.randint(1, dim)
            flujos.append(
                Flujo(
                    m.replace(day=dia),
                    _d(-objetivo * p / total_pesos),
                    "GASTO",
                    f"{rnd.choice(rubros)} {rnd.randint(1, 400)}",  # comercios distintos
                )
            )
        if rnd.random() < 0.10:
            flujos.append(
                Flujo(
                    m.replace(day=rnd.randint(1, dim)),
                    _d(-sueldo * rnd.uniform(0.2, 0.6)),
                    "GASTO",
                    "imprevisto",
                )
            )
    hoy = _sumar_meses(inicio, meses) - timedelta(days=1)
    saldo = sum((f.impacto for f in flujos), Decimal("0"))
    return Historia(sorted(flujos, key=lambda f: f.fecha), saldo, hoy)


def generar(n_usuarios: int = 60, semilla: int = SEMILLA) -> list[Historia]:
    rnd = random.Random(semilla)
    return [generar_usuario(rnd, date(2025, 1, 1)) for _ in range(n_usuarios)]
