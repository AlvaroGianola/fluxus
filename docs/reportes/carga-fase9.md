# Reporte de carga — Fase 9

- **Fecha:** 05/12/2026
- **Herramienta:** k6 0.54.0 (`carga/fluxus.js`) sobre el stack de producción aislado (`compose.carga.yml`, `scripts/carga.sh`).
- **Datos:** 100 % sintéticos. 50 usuarios (`carga-001…050@example.com`), cada uno con 2 cuentas y 12 meses de historia: 13.200 movimientos en total. La siembra tardó 61 s.
- **Resultado:** ✅ se cumplen todos los umbrales y no hubo ningún error.

## Escenario
50 usuarios virtuales (VU):
- **Carga:** rampa de 0 a 50 en 1 minuto, 4 minutos sostenidos y 20 s de bajada (5 min 28 s en total).
- **Sesión:** cada VU inicia sesión una vez, con contraseña y el código de 6 dígitos que lee de mailpit.
- **Iteración**, con pausas de 1 a 5 s entre pasos (como una persona):
  1. **Dashboard:** las 5 consultas de `DashboardPage` en paralelo (resumen, cuentas, categorías, proyección y alertas). Se mide el tiempo hasta que llega la última.
  2. **Registrar un gasto:** incluye la categorización automática (CU-05) y la reevaluación de alertas.
  3. **Historial:** 50 movimientos.
  4. **Simular una compra** (CU-07) y después borrar el escenario, para no llegar a la cuota de escenarios.
- **Rate limit:** apagado en este stack, porque todos los VU salen de la misma IP (la de k6) y el límite por IP los frenaría juntos. Se mide la capacidad del servidor.

## Resultados

| Métrica | Mediana | p90 | p95 | Máximo | Umbral | |
|---|---|---|---|---|---|---|
| Dashboard (5 consultas) | 224 ms | 458 ms | **565 ms** | 933 ms | p95 < 5 s | ✅ |
| Registrar un gasto | 327 ms | 739 ms | **881 ms** | 1,3 s | p95 < 3 s | ✅ |
| Simular una compra | 178 ms | 456 ms | **527 ms** | 849 ms | p95 < 3 s | ✅ |
| Historial | 73 ms | 284 ms | 359 ms | 606 ms | — | |
| Todos los pedidos HTTP | 150 ms | 416 ms | 520 ms | 1,74 s | — | |
| Pedidos fallidos | 0 de 12.269 (0,00 %) | | | | < 1 % | ✅ |

- **Throughput:** 37,4 pedidos/s en promedio y 1.341 iteraciones completas (4,1 por segundo). Ninguna se interrumpió.
- **Checks:** 100 % (5.464 de 5.464), incluidos los 50 logins con 2FA.
- **Memoria de los contenedores al terminar** (en reposo; `docker stats` no da el pico):

  | Contenedor | Memoria |
  |---|---|
  | API | 225 MiB |
  | Postgres | 71 MiB |
  | Worker | 138 MiB |
  | nginx | 17 MiB |

  Límite total de Docker: 1,86 GiB.

## Lectura
- **Holgura:** con 50 personas activas a la vez, el peor p95 (registrar un gasto, 881 ms) queda a menos de un tercio del umbral. La operación más cara es el alta de un movimiento: categoriza, actualiza saldos, audita y reevalúa las alertas dentro del mismo pedido.
- **Un solo proceso alcanza:** la API corre con un único proceso de uvicorn (el rate limit está en memoria, ADR-0019) y aun así sostiene esta carga.
- **Uso realista:** 50 usuarios simultáneos equivalen a varios cientos de usuarios registrados con un uso normal.

## Limitaciones
- **Máquina de medición:** la PC del autor, con Docker limitado a 2 GB de RAM y los datos de Docker en un **disco mecánico**. k6, mailpit y el stack comparten esa misma máquina y se roban CPU entre sí.
- **Sin red real:** no hay latencia de internet ni TLS, y los pedidos van directo a nginx, sin Caddy ni Cloudflare delante.
- **Base chica:** 13.200 movimientos, unos 264 por usuario, lejos de la cuota de 50.000.
- **Corrida única:** no se repitió para medir la varianza.
- **Próximo paso:** repetirla en el servidor final durante la Fase 10 (Oracle ARM o la PC de casa), con el proxy delantero y TLS.

## Cómo repetirla
```powershell
./scripts/carga.ps1 -Vus 50 -Duracion 4m
```
El resumen de k6 queda en `carga/resultado.json`, que no se commitea.
