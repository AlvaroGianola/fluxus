# ADR-0004: Unificar Transacción y Movimiento

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Decisión del plan:** D4

## Contexto
El diccionario de datos del TP tiene las tablas Transacción y Movimiento con datos casi iguales.

## Decisión
Se usa una sola tabla `movimiento` para ingresos, egresos y transferencias.

## Consecuencias
Menos joins y menos riesgo de inconsistencias. Hay que mapear las referencias del TP a la tabla nueva (se documenta en la Fase 3).
