# Informe de la proyección de saldo (H0011)

_Generado por `python -m app.ml.evaluar_proyeccion`. Datos 100 % sintéticos._

- Modelo: `proyeccion-saldo-1.0.0`, recurrentes + LinearRegression (scikit-learn) sobre flujo variable mensual.
- Conjunto: 60 usuarios sintéticos con 12 meses de historia (semilla 20261201).
- Método: backtest. Se proyecta el cierre de cada mes con los datos disponibles al empezar
  ese mes. Las métricas de la tabla usan las 540 proyecciones con
  al menos 3 meses de historia; las parciales (CU-09 A1) se muestran abajo.

| Métrica | Valor |
|---|---|
| **MAE** (métrica principal, D5) | $ 162.294,71 |
| MAPE (criterio del TP: ≤ 15 %), sin saldos cercanos a 0 (504 meses) | **10.32 %** |
| WAPE (suma de errores / suma de saldos) | 6.72 % |
| MAPE bruto, todos los meses | 30.11 % |
| MAPE, mediana | 3.75 % |
| MAPE, percentil 90 | 24.82 % |
| Error medio sobre el gasto mensual | 12.82 % |

MAPE según la historia disponible al proyectar:

| Historia | MAPE |
|---|---|
| parcial (<3 meses) | 19.36 % |
| 3+ meses | 10.32 % |

## Cómo leerlo
- El MAPE compara contra el saldo, que suele ser mucho mayor que el flujo de un mes: por eso
  da bajo. El **error sobre el gasto mensual** es la medida más exigente: cuánto se equivoca
  la proyección comparado con lo que el usuario gasta en un mes.
- Con saldos cercanos a 0 el MAPE se dispara (ver el MAPE bruto). Por eso (D5) el MAPE del
  criterio excluye los meses cuyo saldo real es menor a un cuarto del gasto mensual
  promedio del usuario, y la métrica principal es el MAE. El WAPE no necesita ese corte.
- Los gastos imprevistos (10 % de los meses) no se pueden anticipar: explican la cola del
  percentil 90.
