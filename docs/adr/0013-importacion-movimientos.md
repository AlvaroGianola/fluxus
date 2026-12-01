# ADR-0013: Importación de movimientos desde CSV o Excel (CU-19)

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Origen:** pedido del usuario ("agregá una función para subir movimientos vía Excel o CSV")

## Contexto
Cargar movimientos a mano no escala: los bancos y las tarjetas entregan extractos en CSV o Excel. El TP no tiene un caso de uso para esto, pero la Fase 4 ya preveía importar un CSV etiquetado a mano para entrenar el modelo de categorización.

## Decisión
**CU-19 Importar movimientos** (agregado), en dos pasos y sin estado en el servidor:
1. **`POST /api/movimientos/importar/previsualizar`:** lee, detecta columnas y valida fila por fila. No guarda nada.
2. **`POST /api/movimientos/importar`:** se vuelve a subir el mismo archivo con los números de fila elegidos. El servidor revalida e importa en **una** transacción, todo o nada, con el mismo motor que la carga manual (CU-02/03 y CU-04). No se guardan archivos temporales.

**Formatos y lectura:**
- **CSV:** separador `;`, `,` o tab, detectado solo; UTF-8 (con o sin BOM) o Windows-1252/Latin-1.
- **Excel (`.xlsx`):** con openpyxl en modo solo lectura y con los valores ya calculados; no se evalúan fórmulas ni macros. Los `.xls` viejos no se aceptan.
- **Columnas:** se detectan por sinónimos.
  - Obligatorias: Fecha y Monto, o Débito/Crédito.
  - Opcionales: Tipo, Moneda, Categoría, Cuenta y Descripción.
  - El formato de "Exportar CSV" se puede volver a importar tal cual.
- **Montos:** acepta coma decimal, puntos de miles, `$`/`US$`, `(500)` y `500-`. Los números de Excel se redondean a centavos.
  - Un caso ambiguo como `10,555` se interpreta como miles (10.555).
  - Sin columna Tipo, el signo define el tipo: negativo es gasto.
- **Fechas:** `dd/mm/aaaa`, `dd/mm/aa`, `aaaa-mm-dd`, fechas nativas y números de serie de Excel. Se guardan a las 12:00, hora argentina, para que no se corran de día.

**Reglas de cada fila:**
- Las mismas validaciones de cuenta, moneda y monto que la carga manual.
- Se rechazan las fechas futuras.
- Confirmar la importación cuenta como la confirmación de retroactividad que pide CU-02.
- Una categoría desconocida queda en "Otros", con un aviso.
- Una descripción de más de 200 caracteres se recorta, con un aviso.

**Duplicados:** se marca como posible duplicado una fila con la misma cuenta, día, tipo, monto, moneda y descripción normalizada que un movimiento existente o que otra fila del archivo. Viene **destildado** por defecto.

**Lote:** cada importación tiene un lote. Los movimientos se guardan con `origen = OTRO` y `referencia_externa = "lote:<uuid>"`.
- `GET /api/importaciones` lista los lotes.
- `DELETE /api/importaciones/{lote}` deshace uno completo, revirtiendo los saldos con un UPSERT por cuenta y moneda.

**Límites y seguridad:**
- 2 MB y 5.000 filas por archivo.
- Se verifica que el `.xlsx` sea un zip real y que no se descomprima a algo desmedido (máximo 50 MB y una relación de compresión de 100:1).
- 20 subidas por hora por IP.
- El contenido de las filas no se loguea. La auditoría registra solo `IMPORTACION` e `IMPORTACION_DESHECHA` con `{"cantidad": N}`; no se audita cada alta individual.

**Plantilla:** `GET /api/movimientos/plantilla` devuelve un CSV con datos ficticios.

**Frontend:** botón "Importar" en Movimientos, que abre un panel lateral ancho en tres pasos: archivo y cuenta, vista previa con selección, y resultado con "Deshacer importación".

## Consecuencias
- **Dependencias nuevas:** `openpyxl` y `python-multipart`.
- **`movimientos.registrar`** recibe tres parámetros nuevos (`origen`, `referencia_externa` y `auditar_alta`), sin cambios para quienes ya lo llamaban.
- **Rendimiento:** se valida y registra fila por fila (unas tres consultas por fila). Con 5.000 filas tarda algunos segundos; si hiciera falta, se puede pasar a inserciones en bloque.
- **Fase 4:** la categorización automática podrá aplicarse a los gastos importados que quedaron en "Otros".
