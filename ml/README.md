# ML — Categorización de gastos (Fase 4, CU-05)

El código vive en `backend/app/ml/` porque el modelo se sirve dentro de la API (D7). Esta carpeta guarda la documentación y los informes.

| Archivo | Qué es |
|---|---|
| `backend/app/ml/texto.py` | Normalización de descripciones (minúsculas, sin tildes, sin números y sin ruido bancario como "COMPRA TARJ", "MERPAGO*", "DEB AUT"). |
| `backend/app/ml/dataset.py` | Generador del **dataset sintético etiquetado** (determinista). |
| `backend/app/ml/categorizador.py` | Modelo: TF-IDF (n-gramas de caracteres 2–5 + palabras 1–2) y regresión logística multinomial balanceada. |
| `backend/app/ml/entrenar.py` | Entrenamiento reproducible y generación del informe. |
| `reportes/categorizador.md` y `.json` | Último informe: métricas, precisión por categoría y matriz de confusión. |

## Hoja de datos del dataset (H0007)

- **Origen:** **100 % sintético**. No contiene datos reales de ninguna persona.
- **Generación:** `generar(n_por_categoria=1200, semilla=20261201)`. Con la misma semilla sale siempre el mismo dataset; la *huella* (SHA-256) figura en el informe y en la versión del modelo (`tfidf-logreg-<huella>`).
- **Clases:** las 7 categorías fijas del CU-05: Alimentación, Transporte, Servicios, Entretenimiento, Impuestos, Salud y Otros.
- **Cómo se arma cada ejemplo:** un "comercio" más una plantilla de extracto.
  - Comercio: una marca conocida (Coto, YPF, Edenor, Farmacity…) o un comercio genérico, que es un rubro más un nombre propio ("farmacia san martín").
  - Plantillas: texto tal cual, Título, MAYÚSCULAS, `COMPRA TARJ 1234 …`, `MERPAGO*…`, `DEB AUT …`, `POS … 123456`, `… suc 12`, `… cuota 2/6`, ciudad, etc.
  - Ruido: el 12 % lleva un error de tipeo (letra faltante, invertida o repetida).
- **Conjuntos:**
  - `entrenamiento` (80 %) y `prueba_vistos` (20 %): misma distribución.
  - `prueba_no_vistos`: comercios genéricos con **nombres propios que nunca aparecen en el entrenamiento**. Es la métrica de aceptación de H0008 (≥ 85 %).
  - `prueba_marcas_no_vistas`: 3 marcas por categoría reservadas, que no dicen su rubro. Es **informativa** y muestra el límite del modelo.
- **Limitaciones conocidas:**
  - El vocabulario es de Argentina y está escrito a mano; los extractos reales tienen más variedad.
  - Una marca desconocida que no menciona su rubro no se puede inferir solo con texto (≈ 25 % en `prueba_marcas_no_vistas`). En la app lo cubren las **reglas** del usuario y el **historial de correcciones**: después de corregir un gasto una vez, los siguientes iguales se categorizan solos.
  - Las categorías son fijas, así que todo lo que no encaja en las 6 primeras (ropa, electrónica, mascotas, transferencias…) se etiqueta como "Otros".

## Entrenar

El modelo se entrena **al construir la imagen** del backend (`Dockerfile`) y queda en `/opt/fluxus/modelos`. El archivo `.joblib` no se versiona.

```powershell
# informe actualizado en ml/reportes/ (desde la raíz del repo)
docker compose -f compose.yml -f compose.dev.yml run --rm --no-deps --user root -v "${PWD}/ml/reportes:/reportes" api python -m app.ml.entrenar --salida /tmp/m --reporte /reportes
```

### Con datos reales (opcional, nunca se suben al repo)
1. Exportá tus movimientos o armá un CSV con las columnas `descripcion` y `categoria` en `ml/data/private/etiquetado.csv`. Esa carpeta está en `.gitignore`.
2. Entrená sumando esos ejemplos y guardá el modelo en un volumen local:

   ```powershell
   docker compose -f compose.yml -f compose.dev.yml run --rm --no-deps -v "${PWD}/ml/data/private:/privado:ro" api python -m app.ml.entrenar --salida /opt/fluxus/modelos --csv /privado/etiquetado.csv
   ```

## Precisión sobre datos reales (H0008)

El test automatizado verifica ≥ 85 % sobre comercios sintéticos no vistos. Sobre **datos reales** hay dos formas de medirla:
- **En la app:** *Configuración → Categorización* muestra la **precisión observada**: las sugerencias automáticas que no corregiste sobre el total que llegó a mostrarse. Se actualiza a medida que usás la app.
- **Fuera de la app:** separá una parte de tu CSV etiquetado como validación y compará las categorías predichas con las reales.
