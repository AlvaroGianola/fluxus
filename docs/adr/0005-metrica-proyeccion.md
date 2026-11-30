# ADR-0005: MAE como métrica principal de la proyección

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Decisión del plan:** D5

## Contexto
El TP fija un MAPE ≤ 15%, pero el MAPE se dispara cuando el saldo real se acerca a 0.

## Decisión
La métrica principal es el MAE en pesos; el MAPE se sigue informando aparte.

## Consecuencias
Métricas más honestas. El criterio de aceptación del TP se reinterpreta y queda registrado acá.
