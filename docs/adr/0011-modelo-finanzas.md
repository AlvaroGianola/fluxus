# ADR-0011: Modelo de cuentas, saldos y movimientos (Fase 3)

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Casos de uso:** CU-01, CU-02, CU-03, CU-04, CU-10, CU-11, CU-14 · H0003, H0004, H0005
- **Implementa:** D4 (unificar Transacción y Movimiento)

## Contexto
El TP tiene huecos y contradicciones en esta parte:
- CU-01 exige que existan cuentas, pero no hay ningún caso de uso para crearlas.
- La Tabla 2 guarda un único `saldo_actual` por cuenta, mientras que CU-04 pide el saldo por moneda: por ejemplo, una tarjeta con consumos en ARS y en USD.
- CU-04 A1 dice que el movimiento "queda pendiente" y, al mismo tiempo, que "no se aplican cambios parciales".
- CU-03 A2 depende de CU-06 (alertas), que llega en la Fase 5, y la categorización automática (CU-05) llega en la Fase 4.

## Decisión
1. **Saldos por cuenta y moneda:** una tabla `saldo_cuenta`, con clave primaria `(cuenta_id, moneda)`, reemplaza a `saldo_actual`.
   - Se actualiza con un `INSERT … ON CONFLICT DO UPDATE SET saldo = saldo + delta` (atómico, con bloqueo de fila), en la misma transacción que el movimiento.
   - La cuenta conserva su moneda principal.
2. **`movimiento` unificado (D4):** incluye `usuario_id`, protegido con una FK compuesta `(cuenta_id, usuario_id)` hacia `cuenta(id, usuario_id)`. Así un movimiento no puede quedar asociado a la cuenta de otro usuario.
   - Tipos: INGRESO, GASTO y AJUSTE. El AJUSTE (saldo inicial y correcciones) puede ser negativo, y las proyecciones lo van a ignorar.
   - TRANSFERENCIA queda para más adelante.
3. **Gestión de cuentas agregada:** alta (con saldo inicial opcional como AJUSTE), listado, cambio de alias y de cuenta principal, y baja.
   - Un índice único parcial garantiza una sola cuenta principal por usuario.
   - Una cuenta sin movimientos se borra. Una cuenta con movimientos se archiva, y solo si su saldo está en cero.
4. **CU-04 A1:** si falla la actualización del saldo, se hace rollback completo (ni movimiento ni saldo); no existe un estado "pendiente".
5. **CU-03 A2:** se devuelve la advertencia si el saldo resultante en esa moneda es menor o igual a cero, salvo en tarjetas de crédito, donde el saldo es deuda. La entidad Alerta se crea en la Fase 5.
6. **Categoría:** por ahora la elige el usuario. Si no elige ninguna, queda "Otros". Los ingresos no llevan categoría.
7. **Fechas:** una fecha anterior a hoy (hora argentina) exige `confirmar_retroactivo` (CU-02) y una fecha futura se rechaza. Al editar (CU-14) no se pide confirmación, porque corregir la fecha es justamente el objetivo de esa edición.
8. **Borrado de movimientos:** físico, revirtiendo el saldo.
9. **Auditoría:** registra solo los *nombres* de los campos que cambiaron, sin montos ni descripciones.
10. **Recursos ajenos:** responden 404 con el mensaje de CU-14 A2, para no revelar que existen.

## Consecuencias
- El modelo se aparta de la Tabla 2 (sin `saldo_actual`) y une las Tablas 3 y 4.
- Las cuentas archivadas no aparecen en los balances; por eso se exige saldo cero para archivar.
- `test_invariante_saldo_igual_a_suma_de_movimientos` y `saldos.recalcular_desde_movimientos` permiten verificar la consistencia en cualquier momento.
