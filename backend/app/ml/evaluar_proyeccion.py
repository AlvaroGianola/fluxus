"""Validación de la proyección sobre historias sintéticas (H0011) y su informe.

Para cada usuario sintético se proyecta el cierre de cada mes con los datos disponibles al
empezar ese mes, y se compara con el saldo real (backtest). Las métricas principales usan
las proyecciones con al menos 3 meses de historia (CU-09); las parciales se informan aparte.

Uso: python -m app.ml.evaluar_proyeccion [--usuarios 60] [--informe ../ml/reportes]
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

from app.ml import proyeccion
from app.ml.dataset_proyeccion import SEMILLA, generar

MESES_EVALUADOS = 11  # del mes 2 al 12: incluye proyecciones parciales


def evaluar(n_usuarios: int = 60, semilla: int = SEMILLA) -> dict:
    errores_abs: list[float] = []
    errores_pct: list[float] = []
    errores_pct_bruto: list[float] = []
    suma_real = 0.0
    relativos_gasto: list[float] = []
    por_historial: dict[str, list[float]] = {"parcial (<3 meses)": [], "3+ meses": []}
    for h in generar(n_usuarios, semilla):
        v = proyeccion.validar(h.flujos, h.saldo_final, h.hoy, meses=MESES_EVALUADOS)
        gastos = [-float(f.impacto) for f in h.flujos if f.tipo == "GASTO"]
        gasto_mensual = sum(gastos) / 12
        for e in v.detalle:
            err = abs(float(e.error))
            if e.meses_historial < proyeccion.MIN_MESES:
                if abs(e.real) >= max(v.umbral_mape, 1):
                    por_historial["parcial (<3 meses)"].append(100 * err / abs(float(e.real)))
                continue
            errores_abs.append(err)
            suma_real += abs(float(e.real))
            relativos_gasto.append(err / gasto_mensual)
            if abs(e.real) >= 1:
                errores_pct_bruto.append(100 * err / abs(float(e.real)))
            if abs(e.real) >= max(v.umbral_mape, 1):
                pct = 100 * err / abs(float(e.real))
                errores_pct.append(pct)
                por_historial["3+ meses"].append(pct)
    return {
        "modelo": f"{proyeccion.NOMBRE}-{proyeccion.VERSION}",
        "algoritmo": proyeccion.ALGORITMO,
        "semilla": semilla,
        "usuarios": n_usuarios,
        "proyecciones_evaluadas": len(errores_abs),
        "mae": round(statistics.fmean(errores_abs), 2),
        "mape": round(statistics.fmean(errores_pct), 2),
        "mape_meses": len(errores_pct),
        "mape_bruto": round(statistics.fmean(errores_pct_bruto), 2),
        "wape": round(100 * sum(errores_abs) / suma_real, 2),
        "mape_mediana": round(statistics.median(errores_pct), 2),
        "mape_p90": round(sorted(errores_pct)[int(0.9 * len(errores_pct))], 2),
        "error_sobre_gasto_mensual": round(100 * statistics.fmean(relativos_gasto), 2),
        "mape_por_historial": {
            k: round(statistics.fmean(v), 2) if v else None for k, v in por_historial.items()
        },
    }


def _pesos(x: float) -> str:
    return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def informe_md(m: dict) -> str:
    filas = "\n".join(f"| {k} | {v} % |" for k, v in m["mape_por_historial"].items())
    return f"""# Informe de la proyección de saldo (H0011)

_Generado por `python -m app.ml.evaluar_proyeccion`. Datos 100 % sintéticos._

- Modelo: `{m["modelo"]}`, {m["algoritmo"]}.
- Conjunto: {m["usuarios"]} usuarios sintéticos con 12 meses de historia (semilla {m["semilla"]}).
- Método: backtest. Se proyecta el cierre de cada mes con los datos disponibles al empezar
  ese mes. Las métricas de la tabla usan las {m["proyecciones_evaluadas"]} proyecciones con
  al menos 3 meses de historia; las parciales (CU-09 A1) se muestran abajo.

| Métrica | Valor |
|---|---|
| **MAE** (métrica principal, D5) | $ {_pesos(m["mae"])} |
| MAPE (criterio del TP: ≤ 15 %), sin saldos cercanos a 0 ({m["mape_meses"]} meses) | **{m["mape"]} %** |
| WAPE (suma de errores / suma de saldos) | {m["wape"]} % |
| MAPE bruto, todos los meses | {m["mape_bruto"]} % |
| MAPE, mediana | {m["mape_mediana"]} % |
| MAPE, percentil 90 | {m["mape_p90"]} % |
| Error medio sobre el gasto mensual | {m["error_sobre_gasto_mensual"]} % |

MAPE según la historia disponible al proyectar:

| Historia | MAPE |
|---|---|
{filas}

## Cómo leerlo
- El MAPE compara contra el saldo, que suele ser mucho mayor que el flujo de un mes: por eso
  da bajo. El **error sobre el gasto mensual** es la medida más exigente: cuánto se equivoca
  la proyección comparado con lo que el usuario gasta en un mes.
- Con saldos cercanos a 0 el MAPE se dispara (ver el MAPE bruto). Por eso (D5) el MAPE del
  criterio excluye los meses cuyo saldo real es menor a un cuarto del gasto mensual
  promedio del usuario, y la métrica principal es el MAE. El WAPE no necesita ese corte.
- Los gastos imprevistos (10 % de los meses) no se pueden anticipar: explican la cola del
  percentil 90.
"""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--usuarios", type=int, default=60)
    p.add_argument("--informe", type=Path, help="carpeta donde escribir proyeccion.md/.json")
    args = p.parse_args(argv)
    m = evaluar(args.usuarios)
    print(json.dumps(m, indent=2, ensure_ascii=False))
    if args.informe:
        args.informe.mkdir(parents=True, exist_ok=True)
        (args.informe / "proyeccion.json").write_text(
            json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (args.informe / "proyeccion.md").write_text(informe_md(m), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
