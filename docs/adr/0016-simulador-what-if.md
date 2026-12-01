# ADR-0016: Simulador what-if y recomendación de escenarios (Fase 6)

- **Estado:** aceptada
- **Fecha:** 2026-12-01
- **Casos de uso:** CU-07 (incluye CU-09) · H0014, H0015 · Tablas 11 y 12

## Contexto
- **CU-07** pide simular un gasto futuro (monto, moneda, fecha estimada, tipo de gasto) y mostrar el balance futuro estimado, el nivel de riesgo y el impacto mensual.
  - La simulación no genera movimientos reales.
  - La fecha debe ser posterior a hoy.
  - Tiene que responder en menos de 3 s.
  - Cursos alternativos: A1 (datos inválidos) y A2 (error de procesamiento).
- **H0014:** el escenario se crea sin modificar los datos reales.
- **H0015:** comparar contra la proyección base y recomendar el escenario de mayor saldo mínimo proyectado.
- **Prototipo "Simulador de gastos"** (pp. 102–103): formulario a la izquierda; a la derecha, saldo actual, saldo proyectado, variación y evaluación de riesgo. Incluye una caja de "equivalencia en ARS".

## Decisión
**1. Motor** (`app/ml/escenarios.py`, funciones puras):
- **Cómo se calcula:**
  - Se calcula una sola vez la proyección base con `proyectar()` (CU-09).
  - Los movimientos simulados **no se mezclan con el historial**: alterarían la regresión y la detección de recurrentes.
  - Se aplican sobre la serie diaria ya proyectada: cada día suma el acumulado de los simulados hasta esa fecha. De ahí salen los cierres mensuales, el saldo mínimo con su fecha, la fecha de quiebre y el riesgo.
- **Riesgo:** sigue los criterios de las alertas (ADR-0015).
  - **ALTO** si el saldo llega a ≤ 0 dentro del horizonte.
  - **MEDIO** si el mínimo queda por debajo del colchón (¼ del gasto mensual promedio; sin historial, 10 % del saldo) o si el neto mensual queda negativo.
  - **BAJO** en cualquier otro caso. Con un gasto único, usa el mensaje del prototipo: "Esta compra es segura…".
- **"Saldo proyectado luego del gasto":** el cierre del mes del último movimiento simulado. La variación se mide contra la base en ese mismo punto, en monto y en porcentaje.
- **Horizonte:** el mismo de la proyección (cierre de dentro de 6 meses). Lo que cae fuera, o en una fecha pasada, se guarda pero no se considera, y se avisa.
- **Recomendación (H0015):** gana el mayor saldo mínimo. Si hay empate, gana el mayor saldo al final del horizonte. La base es la referencia, no compite.
- **Sin historial:** la proyección base es plana, así que la simulación se basa en el saldo actual (nota de CU-07) y se marca como parcial.

**2. Datos** (migración `0007`):
- **`escenario_simulacion` (Tabla 11):**
  - Estados BORRADOR, EJECUTADO, ARCHIVADO y ELIMINADO (este último es un borrado lógico).
  - Agrega `moneda`, `fecha_ejecucion` y `resultado` (JSONB con la foto del último cálculo, solo para listar). Al abrir un escenario se recalcula siempre con los datos del día.
- **`escenario_movimiento` (Tabla 12):** tipo EGRESO o INGRESO, monto > 0, `es_modificacion`. Agrega `categoria_id` (opcional; el prototipo pide categoría).
- **Cuotas:** se expanden al guardar en N filas mensuales. El total se reparte en partes iguales y el redondeo queda en la última cuota. Si el día no existe en un mes, se usa el último día de ese mes.
- **`es_modificacion`:** cambia un compromiso recurrente detectado (por ejemplo "si sube el alquiler" o "si dejo Netflix").
  - Guarda la diferencia mensual, desde el próximo cobro hasta el final del horizonte.
  - Es la única parte que cambia el neto mensual del escenario. Las cuotas y los gastos únicos son transitorios.

**3. API** (`app/api/escenarios.py`):

| Endpoint | Para qué |
|---|---|
| `POST /api/simulaciones` | Formulario del CU-07. Crea el escenario de un movimiento ya EJECUTADO y devuelve el resultado completo: tarjetas, impacto mensual y serie base contra escenario |
| `GET/POST /api/escenarios` · `GET/PATCH/DELETE /api/escenarios/{id}` | CRUD de escenarios con varios movimientos y modificaciones |
| `POST /api/escenarios/{id}/ejecutar` · `POST /api/escenarios/{id}/archivar` | Recalcular y archivar |
| `GET /api/escenarios/comparacion?moneda=&ids=` | H0015. Sin `ids`, compara los activos de la moneda (hasta 10). Mezclar monedas devuelve 422 |

- **Mensajes:** A1 usa el texto del TP, tanto para la validación de Pydantic como para las fechas y la categoría. A2 responde 503 con el texto del TP.
- **Seguridad:** chequeo de propiedad (uno ajeno o eliminado devuelve 404, igual que uno inexistente) y auditoría con la cantidad y el estado, sin montos ni nombres.
- **Lo que no toca:** nada escribe en `movimiento`, `saldo_cuenta`, `alerta` ni `notificacion`, y hay tests para eso.

**4. Moneda (decisión del usuario, opción a):**
- La caja **"Equivalencia en ARS" del prototipo se omite**. El gasto impacta la proyección de su propia moneda, sin conversión, igual que las alertas.
- No se agrega ninguna fuente de tipo de cambio.
- Solo se puede simular en una moneda con alguna cuenta activa que no sea tarjeta de crédito (las mismas monedas que se proyectan).

**5. UI** (`/simulador`):
- **Página:** "Simulador de gastos", según el prototipo:
  - Formulario con gasto o ingreso, nombre, monto, moneda, categoría, cuotas y fecha (mínimo, mañana).
  - Tarjetas de resultado.
  - Tarjeta para cambiar un compromiso recurrente.
  - Gráfico con la base punteada contra el escenario.
  - Tabla de impacto mensual.
  - "Escenarios guardados" con selección, "Comparar", archivar y eliminar. Eliminar se confirma en el mismo botón, sin `window.confirm`.
  - Tabla comparativa con la insignia **Recomendado**.
- **Navegación:** se habilitan "Simulador" en el menú, "Simular gasto futuro" en el dashboard y "Ver simulador" en las alertas.

## Consecuencias
- **Rendimiento:** cada pedido hace una sola proyección base y la aplica en O(días + movimientos). Con 12 meses de historia y 10 escenarios, la comparación tarda milisegundos, y hay un test de menos de 3 s.
- **Escenarios que envejecen:** los movimientos de un escenario viejo que ya pasaron dejan de considerarse. La foto del listado puede quedar desactualizada, pero el detalle siempre recalcula.
- **Límites:**
  - 30 movimientos y 10 modificaciones por escenario, y 300 filas en total después de expandir las cuotas.
  - Hasta 24 cuotas.
  - Las cuotas que pasan el horizonte de 6 meses no se cuentan.
- **Mejora posible:** extender el horizonte del simulador, o consolidar varias monedas si algún día se agrega un tipo de cambio.
