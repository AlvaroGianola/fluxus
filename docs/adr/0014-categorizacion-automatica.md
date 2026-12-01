# ADR-0014: Categorización automática de gastos (Fase 4, CU-05)

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Casos de uso:** CU-05 · H0006, H0007, H0008 · implementa D7

## Contexto
El CU-05 pide categorizar cada gasto de forma automática e inmediata en una de 7 categorías fijas, usando "Otros" si no se identifica. H0006 pide reglas manuales como alternativa al modelo; H0007, un dataset etiquetado y un entrenamiento reproducible; H0008, una precisión de al menos 85 %. No hay datos reales disponibles para entrenar.

## Decisión
**1. Orden de decisión** (`app/services/categorizacion.py`; gana el primero que da resultado):

| Paso | Fuente | Confianza |
|---|---|---|
| 1 | Reglas del usuario (Tabla 6), activas, por prioridad descendente | 1,00 |
| 2 | Historial: un gasto del usuario con la misma descripción normalizada, categorizado a mano | 0,95 |
| 3 | Modelo TF-IDF + regresión logística, si la confianza es de al menos `NLP_UMBRAL` (0,55) | la del modelo |
| 4 | "Otros" (CU-05 A1) | — |

**Una categoría manual nunca se pisa.**
- Al editar, se recategoriza si se pide (`categoria_id: null`), si el movimiento pasa a ser gasto o si cambia la descripción de un gasto con categoría automática.
- Al pedir una recategorización, la elección anterior del propio gasto no cuenta como historial.

**2. Modelo** (`app/ml/`):
- Representación: n-gramas de caracteres `char_wb` 2–5 (robustos a abreviaturas y errores de tipeo) más palabras 1–2, con `sublinear_tf`.
- Clasificador: `LogisticRegression` multinomial con `class_weight="balanced"`.
- Las etiquetas son nombres de categoría, así el modelo no depende de los ids de la base.

**3. Dataset sintético** documentado en `ml/README.md` (hoja de datos):
- Determinista, con semilla fija y una huella SHA-256 que forma parte de la versión del modelo.
- Tres conjuntos de prueba:
  - Comercios vistos.
  - **Comercios no vistos:** nombres propios nuevos. Es la métrica de aceptación de H0008.
  - **Marcas no vistas sin rubro:** informativo, muestra el límite del modelo.

**4. Entrenamiento al construir la imagen:**
- `RUN python -m app.ml.entrenar` en el Dockerfile; el modelo queda en `/opt/fluxus/modelos`.
- El `.joblib` no se versiona; se versiona el informe (`ml/reportes/`).
- `joblib` usa pickle: solo se cargan modelos de `MODELOS_DIR`, nunca archivos subidos por usuarios.

**5. Datos:**
- **`regla_categorizacion`** (Tabla 6). Condiciones en JSONB: `palabras`, `coincidir` (alguna o todas) y `monto_min` / `monto_max` opcionales.
- **`categorizacion_automatica`** (Tabla 7):
  - `movimiento_id` en lugar de `transaccion_id` (D4).
  - Agregados: `metodo` y `corregida`, que se marca cuando el usuario cambia a mano la categoría sugerida.
- **`movimiento`:** suma `categoria_origen` (MANUAL, REGLA, HISTORIAL, MODELO u OTROS) y `categoria_confianza`.
  - La migración `0005` completa los gastos existentes: los que estaban en "Otros" quedan como OTROS y el resto como MANUAL.
- **La Tabla 8 (ModeloPredictivo)** queda para la Fase 5, porque el TP la asigna a la proyección.

**6. H0008:**
- Un test automatizado exige al menos 85 % sobre comercios no vistos; el modelo completo da **98,8 %**.
- En la app se mide la **precisión observada** (sugerencias no corregidas sobre el total evaluado) con datos reales.
- La validación con datos reales etiquetados queda a cargo del usuario, con `--csv`.

**7. Sin modelo** (archivo faltante o dañado): la API sigue funcionando, `/api/health` informa `nlp: sin_modelo` y los gastos quedan en "Otros".

**8. Importación (CU-19):**
- Una categoría del archivo que coincide con una existente se guarda como MANUAL.
- Si falta o no coincide, se aplica CU-05.
- La vista previa ya muestra la categoría y el método.

**9. API:**
- `GET/POST/PATCH/DELETE /api/reglas`.
- `POST /api/categorizacion/recategorizar`.
- `POST /api/categorizacion/sugerir` (vista previa en el formulario).
- `GET /api/categorizacion/metricas`.

## Consecuencias
- **Dependencias nuevas:** scikit-learn y joblib, que traen numpy y scipy. La imagen crece unos 100 MB y el build suma unos 15 s de entrenamiento.
- **Límite del texto solo:** las marcas desconocidas que no mencionan su rubro tienen un 25 % de acierto en la prueba sintética. Lo cubren las reglas y el historial: después de una corrección, el sistema aprende ese gasto.
- **Un solo modelo para todos:** la personalización es por reglas e historial, no por modelos por usuario.
- **Costo por gasto:** el contexto (reglas e historial) se arma una vez por pedido o por importación. Con volúmenes altos de gastos manuales conviene cachearlo.
