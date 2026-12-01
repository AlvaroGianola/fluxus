# ADR-0015: Proyección del saldo y alertas de quiebre de caja (Fase 5)

- **Estado:** aceptada
- **Fecha:** 2026-12-01
- **Casos de uso:** CU-09, CU-06 (y parte de CU-08) · H0009–H0013 · implementa D5 y D6

## Contexto
- **CU-09** pide proyectar ingresos, gastos y saldo a 1, 3 y 6 meses. Debe usar las tendencias de al menos los últimos 3 meses y considerar los compromisos recurrentes. Con poco historial, la proyección es parcial y se avisa (A1).
- **CU-06** pide alertar en tiempo real ante:
  - un saldo proyectado insuficiente (curso normal),
  - una tendencia negativa con saldo positivo (A1),
  - un saldo negativo o déficits recurrentes (A2).
- **H0011** fija un MAPE ≤ 15 %. **D5** ya había establecido el MAE como métrica principal.
- **H0013** pide aviso por notificación y por correo, y registrar el envío.

## Decisión
**1. Modelo** (`app/ml/proyeccion.py`, funciones puras). La fórmula base es *saldo futuro = saldo actual + compromisos recurrentes + flujo variable*.
- **Recurrentes:**
  - Misma descripción normalizada, una vez por mes.
  - Presentes en al menos el 75 % de los últimos 6 meses cerrados (mínimo 3), con monto estable (coeficiente de variación ≤ 0,35).
  - Se proyectan con su último monto, en su día habitual del mes.
- **Flujo variable:**
  - Es el resto del neto mensual. Los meses atípicos se recortan con MAD (un imprevisto no tuerce la recta).
  - Se ajusta un `LinearRegression` de scikit-learn sobre los últimos 6 meses cerrados.
  - El valor ajustado del último mes es el nivel esperado.
  - La pendiente **no se extrapola**: en el backtest, extrapolarla 1 o 3 meses empeoró el error del 12,9 % al 14,3 % y al 16,1 % del gasto mensual. La pendiente se usa en las reglas de tendencia.
- **Banda del 80 %:** ±1,28·σ·√meses, con σ el desvío de los residuos. Se ensancha ×1,5 si la proyección es parcial.
- **Serie y fechas:** serie diaria hasta el cierre de dentro de 6 meses y fecha de quiebre (primer día con saldo ≤ 0).
- **Confianza:** heurística entre 0 y 1 a partir de la historia y del ruido relativo al gasto. Es ≤ 0,5 si hay menos de 3 meses.
- **Qué se proyecta:**
  - El saldo consolidado de las cuentas activas de la moneda, el mismo del KPI "Saldo actual".
  - **Las tarjetas de crédito se incluyen:** sus consumos son salidas reales. Este punto ajusta lo propuesto en el plan, que las excluía, porque excluirlas subestimaba los egresos.
  - Los AJUSTE mueven el saldo pero no son flujo.
  - Una moneda que solo tiene tarjeta no se proyecta ni alerta (su saldo es deuda).
- **Parcial (CU-09 A1):** menos de 3 meses cerrados. Sin meses cerrados, se extrapola el mes en curso.

**2. Validación (H0011, D5):**
- `validar()` hace un backtest: proyecta el cierre de cada mes con los datos que había al empezar ese mes y lo compara con el saldo real, reconstruido hacia atrás.
- **Métricas:**
  - **MAE** como métrica principal.
  - **MAPE**, sin los meses cuyo saldo real es menor a ¼ del gasto mensual promedio. Cerca de 0 el porcentaje se dispara (D5).
  - **WAPE**, que no necesita ese corte.
  - El **MAPE bruto**, informado aparte.
- **Datos sintéticos** (`app/ml/dataset_proyeccion.py`): 60 usuarios × 12 meses, con aumentos, extras, imprevistos y un tercio con gasto creciente. Resultados con 3+ meses de historia (`ml/reportes/proyeccion.md`):

  | Métrica | Valor |
  |---|---|
  | MAPE | **10,3 %** |
  | WAPE | 6,7 % |
  | Mediana | 3,8 % |
  | MAPE bruto | 30 % |
  | Error sobre el gasto mensual | 12,8 % |
  | MAPE parcial | 19,4 % |

  Un test exige un MAPE ≤ 15 %.
- **Datos reales:** `GET /api/proyeccion/precision` muestra el mismo backtest con los datos del usuario.

**3. Datos** (migración `0006`):
- **`modelo_predictivo` (Tabla 8):** registro versionado (`proyeccion-saldo` 1.0.0, REGRESION_LINEAL) con métricas. El worker las calcula al iniciar y cada domingo: el backtest sintético y el promedio por usuario, sin datos personales.
- **`proyeccion_mensual` (Tabla 10):**
  - Agrega `moneda`, intervalo inferior y superior, `meses_historial`, `parcial` y `modelo_id`.
  - Una fila por (usuario, moneda, mes), que se reemplaza en cada cálculo.
  - **Absorbe la Tabla 9** (ResultadoPrediccion): cada fila ya es el resultado con su intervalo y confianza. Una tabla aparte duplicaría los datos, como pasaba con Transacción y Movimiento (D4).
- **`alerta` (Tabla 13):**
  - Agrega `clave` (deduplicación, con índice único parcial sobre las vigentes), `moneda`, `datos` y `fecha_resolucion`.
  - Estados: ACTIVA, LEIDA y RESUELTA.
- **`notificacion` (Tabla 14):** `data` registra `alerta_id`, la severidad y el resultado del correo (ENVIADO, FALLIDO, DESACTIVADO o NO_CORRESPONDE).
- **`usuario.alertas_correo`:** la preferencia del usuario, activada por defecto.

**4. Reglas** (`app/services/alertas.py`, por moneda):

| Severidad | Tipo | Condición | Mensaje |
|---|---|---|---|
| CRITICA | QUIEBRE_CAJA | saldo actual ≤ 0 | CU-06 A2 (textual) |
| CRITICA | QUIEBRE_CAJA | 3+ meses cerrados seguidos con balance en baja | CU-06 A2 (déficits recurrentes) |
| ALTA | QUIEBRE_CAJA | saldo > 0 y quiebre proyectado en ≤ 30 días | CU-06 curso normal (textual) + fecha |
| MEDIA | SALDO_BAJO | neto mensual proyectado < 0, sin alertas urgentes | CU-06 A1 (textual) + saldo a 3 meses |
| BAJA | GASTO_ALTO | una categoría ya gastó en el mes 1,5 veces su promedio de 3 meses (y > 10 % del gasto mensual) | propio |
| BAJA | SUSCRIPCION | un compromiso recurrente se cobró 2+ veces en el mes | propio |

- Cada condición tiene una clave. Mientras sigue vigente, no se repite ni se renotifica (solo se actualizan los datos). Cuando deja de cumplirse, pasa a RESUELTA. Si vuelve a pasar, es una alerta nueva.
- **Nivel de riesgo (CU-08):**
  - ALTO con alertas ALTA o CRITICA vigentes.
  - MEDIO con alertas MEDIA.
  - BAJO en cualquier otro caso. BAJA e INFO no suben el nivel.

**5. Cuándo se evalúa:**
- **En tiempo real:** después de crear, editar o borrar movimientos, de crear o archivar cuentas y de importar o deshacer una importación.
  - Corre dentro del mismo pedido, después de confirmar la operación.
  - Si falla, se registra y no rompe la operación: CU-06 dice que las alertas son informativas.
- **Job nocturno** (`proyeccion_nocturna`, 04:00): todos los usuarios activos. Cubre lo que cambia con el paso del tiempo.
- **`GET /api/proyeccion`:** calcula y guarda la proyección (H0010).

**6. Canales (D6, H0013):**
- Cada alerta nueva genera una notificación en la app.
- Las ALTA y CRITICA también se envían por correo si el usuario no lo desactivó (Configuración → Seguridad).
- El correo sale después del commit: un SMTP caído no deshace la alerta y queda registrado como FALLIDO.

**7. API:**
- `GET /api/proyeccion?moneda=` y `GET /api/proyeccion/precision?moneda=`.
- `GET /api/alertas?estado=VIGENTES|ACTIVA|LEIDA|RESUELTA|TODAS&severidad=`, `POST /api/alertas/{id}/leer` y `POST /api/alertas/leer-todas`. Leer una alerta marca también su notificación.
- `GET /api/notificaciones`, `POST /api/notificaciones/{id}/leer` y `POST /api/notificaciones/leer-todas`.
- `PATCH /api/me` acepta `alertas_correo`.

**8. UI (prototipos "Dashboard financiero" y "Alertas Financieras"):**
- **KPIs:** saldo actual, saldo proyectado a fin de mes, riesgo financiero y resultado del mes (con ingresos y gastos).
- **Gráfico:** saldo real de 30 días más la línea proyectada punteada con banda hasta el cierre.
- **Tarjeta oscura "Alertas inteligentes":** alertas vigentes y nivel de riesgo.
- **Tarjetas de proyección y de recurrentes:** saldo a 1, 3 y 6 meses, días al descubierto, neto mensual y confianza.
- **Centro de alertas:** pestañas, filtro por severidad, "Marcar leída" y la tabla de precisión.
- **Navegación:** campana de notificaciones en la barra superior y "Alertas" habilitado en el menú.
- **Cada bloque falla por separado** (CU-08: aviso parcial).
- "Simular gasto futuro" y "Ver simulador" siguen como **Pronto** (Fase 6).

## Consecuencias
- **Sin dependencias nuevas:** scikit-learn ya estaba desde la Fase 4.
- **Costo por movimiento:** una proyección por moneda, con hasta 12 meses de historia y una regresión de pocos puntos. Son milisegundos para un usuario. Con importaciones grandes se evalúa una sola vez por lote.
- **Ajuste respecto del plan:** las tarjetas de crédito entran en la proyección. Es más conservador para las alertas.
- **Límites:** no predice imprevistos (explican la cola del error: percentil 90 ≈ 25 %). Los recurrentes se reconocen por la descripción: un mismo servicio con descripciones distintas cada mes queda como variable.
- **Mejora posible:** si se registran varias monedas, alertas consolidadas con tipo de cambio (hoy cada moneda va por separado, sin conversión).
