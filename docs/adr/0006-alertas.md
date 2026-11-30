# ADR-0006: Alertas por correo y dentro de la app

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Decisión del plan:** D6

## Contexto
El TP proponía notificaciones push, pero el MVP no tiene app nativa.

## Decisión
Las alertas se envían por correo (SMTP) y se muestran en la app. No hay push.

## Consecuencias
Depende de la entregabilidad del correo (riesgo R6: SPF/DKIM).
