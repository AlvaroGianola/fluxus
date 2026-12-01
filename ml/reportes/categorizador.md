# Informe del categorizador — tfidf-logreg-4f64757e66

- Entrenado: 2026-12-01T01:12:41+00:00 · scikit-learn 1.9.1
- Ejemplos de entrenamiento: 6720 (extra etiquetados a mano: 0)
- Umbral de confianza: 0.55 (por debajo, el gasto queda en "Otros", CU-05 A1)
- Huella del dataset: `4f64757e66090e21…`

## Resultado

| Conjunto | n | Precisión top-1 | Precisión con umbral | F1 macro |
|---|---|---|---|---|
| Comercios vistos | 1680 | 99.7% | 98.0% | 0.981 |
| **Comercios no vistos** (aceptación H0008) | 1400 | 99.7% | **98.8%** | 0.988 |
| Marcas no vistas, sin rubro (informativo) | 700 | 30.6% | 25.4% | 0.280 |

"Comercios no vistos" son nombres nuevos que incluyen el rubro ("Farmacia La Colonia").
"Marcas no vistas" son cadenas que el modelo nunca vio y que no dicen qué venden: ahí el
modelo no tiene de dónde inferir, y en la app lo cubren las **reglas** del usuario y el
**historial de correcciones** (después de corregir una vez, se aprende).

Criterio H0008: precisión con umbral ≥ 85% sobre comercios no vistos →
**CUMPLE**.

## Por categoría (comercios no vistos)

| Categoría | Precisión | Recall | F1 | Soporte |
|---|---|---|---|---|
| Alimentación | 0.99 | 0.99 | 0.99 | 200 |
| Transporte | 1.00 | 0.99 | 0.99 | 200 |
| Servicios | 0.99 | 0.99 | 0.99 | 200 |
| Entretenimiento | 1.00 | 0.98 | 0.99 | 200 |
| Impuestos | 1.00 | 0.96 | 0.98 | 200 |
| Salud | 1.00 | 1.00 | 1.00 | 200 |
| Otros | 0.93 | 0.99 | 0.96 | 200 |

> Datos sintéticos. La precisión sobre datos reales se mide con
> `python -m app.ml.entrenar --csv <etiquetado.csv>` y con la "precisión observada" de la app.
