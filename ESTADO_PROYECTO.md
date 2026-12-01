# ESTADO_PROYECTO.md — Fluxus

_Última actualización: 30/11/2026 · Sesión 2 (Fases 0, 2, 3, rediseño de UI, CU-19 y Fase 4)_

## Estado general
**Último trabajo:** Fase 4, categorización automática de gastos (CU-05 · H0006–H0008, ADR-0014), con los tests en verde. **Todavía no tiene commit:** se espera el OK del usuario.

Antes: CU-19, importación desde CSV o Excel (`60c7d96`, en `origin/main`, CI en verde); rediseño de la UI y CU-16, CU-17 y CU-18 (`92aba35`).

- Fase 0: terminada (commit `ade3125`).
- Fase 2: terminada (commit `cffa99e`, en `origin/main`, CI de GitHub en verde).
- Fase 3: terminada (commit `3ce751e`, en `origin/main`).
- **Parte visual de la Fase 7: adelantada** (ADR-0012). La Fase 7 queda reducida a las tarjetas prospectivas, el centro de alertas, el simulador y las pruebas E2E.
- **Fase 1: diferida** por decisión del usuario. Se desarrolla e itera en local; el usuario se encarga más adelante del despliegue.
- **Fase 4:** terminada (sin commit todavía).
- **Próxima:** Fase 5 (proyección del saldo y alertas: CU-09, CU-06 · H0009–H0013). Hay que planificarla y esperar la aprobación.

Remoto: https://github.com/AlvaroGianola/fluxus (**público**). El PDF del TP está en `docs/especificacion/` y queda ignorado por git porque tiene datos personales. El texto extraído para consultarlo se puede regenerar con pypdf en un contenedor; ver la sección de notas.

## Tareas completadas
### Sesión 1
- Análisis del TP, evaluación del hosting y plan (`docs/PLAN.md`).

### Sesión 2 — Fase 0 (esqueleto)
- Plan v1.1 aprobado, ADRs 0001–0009, repo y CI.
- FastAPI, worker, Alembic, Vite/React y compose base + dev, con los scripts `dev.ps1` y `test.ps1`.

### Sesión 2 — Fase 2 (identidad: CU-12, CU-13)
- Registro y activación (24 h), login con OTP (10 min), bloqueo de 15 minutos tras 5 fallos.
- JWT de 15 minutos y refresh rotativo de 7 días, rate limiting, RBAC y auditoría.
- Ver el ADR-0010.

### Sesión 2 — Fase 3 (CU-01–04, 10, 11, 14 · H0003–H0005)
- **Modelo:** migración `0003` con `categoria` (7 del sistema), `cuenta`, `saldo_cuenta` (saldo por cuenta y moneda) y `movimiento` (une Transacción y Movimiento, D4). Detalle en el ADR-0011.
- **API:**
  - `GET/POST /api/cuentas` y `PATCH/DELETE /api/cuentas/{id}`.
  - `GET /api/categorias`.
  - `POST/GET /api/movimientos` y `GET/PATCH/DELETE /api/movimientos/{id}`.
  - `GET /api/balances`.
  - Todos usan los mensajes textuales del TP.
- **CU-04:** el saldo se actualiza con un UPSERT atómico en la misma transacción que el movimiento; si falla, rollback completo.
- **CU-03 A2:** la advertencia de saldo insuficiente se devuelve en la respuesta. No aplica a tarjetas de crédito. La alerta persistente llega en la Fase 5.
- **Retroactivos y fechas futuras:** una fecha pasada exige confirmación; una fecha futura se rechaza.
- **Propiedad:** chequeo en cada recurso, con FK compuesta movimiento→cuenta→usuario y 404 ante recursos ajenos.
- **Frontend:**
  - Barra de navegación.
  - Inicio con el saldo total.
  - Registrar (selector Ingreso/Gasto).
  - Histórico con filtros, paginado, edición en línea y eliminación.
  - Balances por moneda y por cuenta.
  - Cuentas: alta, marcar principal y eliminar o archivar.
  - Montos con formato `es-AR`.
- **Seed sintético:** `scripts/seed-dev.ps1` → `python -m app.scripts.seed_dev`, solo en dev.
  - Crea `dev@example.com` con 3 cuentas (caja ARS, Visa ARS+USD, ahorro USD) y 137 movimientos de 6 meses, con semilla fija.
  - La contraseña está en `.env` como `DEV_SEED_PASSWORD`.
- **Tests:**
  - Backend: 138 tests. Cubren cuentas, todos los cursos de CU-01/02/03/14, atomicidad (falla simulada), concurrencia (20 gastos en paralelo), multimoneda, histórico con filtros y paginado, balances, el invariante "saldo = suma de movimientos" con 60 operaciones aleatorias, auditoría sin montos y la sincronía entre modelos y migraciones.
  - Frontend: 30 tests.
- **Verificación manual:**
  - Seed cargado y saldos de las 3 cuentas consistentes con sus movimientos.
  - En el navegador: login con el usuario sintético, totales correctos, histórico con filtros combinados, edición de un monto con el balance recalculado (+$100 reflejado en Visa y en el total).

### Sesión 2 — Fase 4: categorización automática (CU-05 · H0006–H0008, ADR-0014)
- **Orden de decisión:** reglas del usuario → historial de correcciones manuales → modelo TF-IDF + regresión logística (umbral 0,55) → "Otros". Una categoría manual nunca se pisa.
- **ML (`backend/app/ml/`):**
  - Normalización y dataset sintético determinista: 8.400 ejemplos, comercios no vistos y marcas no vistas.
  - Entrenamiento reproducible al construir la imagen (unos 15 s) e informe en `ml/reportes/`.
  - Hoja de datos en `ml/README.md`.
  - **Métricas:** 98,0 % en comercios vistos, **98,8 % en comercios no vistos (H0008 cumple)** y 25,4 % en marcas no vistas sin rubro (informativo; lo cubren reglas e historial).
- **Datos:** migración `0005` con `regla_categorizacion` (Tabla 6), `categorizacion_automatica` (Tabla 7, con `metodo` y `corregida`) y `movimiento.categoria_origen` / `categoria_confianza`, más el relleno de los gastos existentes.
- **Integración:**
  - Alta sin categoría (CU-03 paso 8).
  - Edición: al cambiar la descripción, pasar a gasto o pedir "automática"; al corregir, marca la sugerencia como corregida.
  - Importación: una categoría del archivo que coincide queda MANUAL; si no, se aplica CU-05.
  - Recategorización a pedido.
- **API:** `/reglas` (alta, cambios y baja), `/categorizacion/recategorizar`, `/categorizacion/sugerir`, `/categorizacion/metricas`, y `nlp` en `/api/health`.
- **Frontend:**
  - Movimientos: columna "Categorización" (*Automática 87 %*, *Regla*, *Aprendida*, *Manual*, *Sin identificar*) e indicador "Categorías automáticas".
  - Formulario: "Automática (NLP)" por defecto con sugerencia en vivo; al corregir, ofrece crear una regla.
  - Configuración → Categorización: métricas del modelo y del uso real, reglas y botón de recategorizar.
- **Seed:** el 40 % de los gastos sin categoría elegida, para que se vea CU-05.
- **Tests:**
  - Backend: 271 (44 de categorización). Cubren normalización, dataset determinista, precisión ≥ 85 %, predicciones típicas, el orden de decisión, la integración con alta, edición e importación, recategorizar, las reglas, la propiedad, las métricas, health, el caso sin modelo y la migración.
  - Frontend: 44.
- **Verificación en el stack real:**
  - Health con `nlp: ok`.
  - Con el seed, 41 gastos se categorizaron solos (31 por historial y 10 por modelo), todos correctos.
  - En el navegador: la columna, el indicador y la pestaña Categorización.

### Sesión 2 — CU-19 Importar movimientos (ADR-0013)
- **Botón "Importar" en Movimientos:** abre un panel en tres pasos: archivo y cuenta, vista previa con selección (válidas tildadas, duplicados destildados, errores deshabilitados) y resultado con "Deshacer importación".
- **Backend:**
  - `lectura_archivos.py`: CSV con separador y codificación detectados solos; XLSX con openpyxl en solo lectura y protección contra zip bombs; límites de 2 MB y 5.000 filas.
  - `importacion.py`: detecta columnas por sinónimos (incluye Débito/Crédito); interpreta montos y fechas en estilo argentino y de Excel; valida cada fila, detecta duplicados, importa todo o nada como un lote y permite deshacerlo.
  - **Endpoints:** `/movimientos/importar/previsualizar`, `/movimientos/importar`, `/movimientos/plantilla`, `GET /importaciones` y `DELETE /importaciones/{lote}`.
- **Tests:**
  - Backend: 227 (53 de importación). Cubren la lectura de montos y fechas, CSV con `;` o `,`, Latin-1, débito/crédito, XLSX nativo, errores por fila, duplicados, archivos inválidos, límites, cuentas ajenas, atomicidad, deshacer, ida y vuelta con "Exportar CSV", la plantilla y la auditoría sin datos.
  - Frontend: 40.
- **Verificación en el stack real:** un CSV sintético estilo banco detectó bien las columnas (Rubro → Categoría), un duplicado y un error.
  - Al importar 3 filas, el saldo subió exactamente +69.450.
  - Al deshacer volvió a 3.047.153.
  - La auditoría quedó solo con `{"cantidad": 3}`.

### Sesión 2 — Rediseño de UI y casos agregados (ADR-0012)
- **Pedido del usuario:** la UI no respetaba los prototipos del PDF. Además autorizó agregar "Olvidé mi contraseña" y los casos de uso que hicieran falta, y revisar las decisiones.
- **Prototipos analizados:** pp. 99–106 (Login, Dashboard 1 y 2, Simulador, Alertas y Movimientos), extraídos con pymupdf a imágenes en el scratchpad.
- **Frontend:**
  - Sistema de diseño en `index.css`, con los tokens de los prototipos, la fuente Inter servida desde la app y los íconos lucide.
  - `AppLayout` con la barra lateral y la barra superior (buscador, moneda, usuario). Es responsive, con menú hamburguesa.
  - `AuthLayout` en dos columnas.
  - Dashboard con indicadores, gráfico de evolución en SVG, torta de categorías, saldo por cuenta, movimientos recientes y avisos parciales.
  - Movimientos con indicadores del filtro, filtros avanzados con chips, tabla, exportar CSV y panel lateral de alta y edición.
  - Configuración con Perfil, Seguridad y Cuentas.
  - Recuperar y restablecer contraseña, y reenviar el código en el login.
- **Backend:**
  - **Casos de uso agregados:** CU-16 recuperar contraseña (`/auth/recuperar` y `/auth/recuperar/confirmar`), CU-17 cambiar contraseña (`/auth/password`) y CU-18 perfil (`PATCH /me`).
  - **CU-13:** reenvío del código (`/auth/login/reenviar`).
  - **Consultas:** `GET /resumen`, filtros `q` y `moneda` con los totales del histórico, y `GET /movimientos/exportar` en CSV.
  - **Migración `0004`:** `token_verificacion.proposito`.
- **Revisión de D1–D9:** se mantienen todas (justificado en el ADR-0012). Se ajustan dos cosas: el plan de fases (la Fase 7 queda reducida) y el modo oscuro, que pasa a tema claro único.
- **Tests:** 174 de backend y 38 de frontend, todos en verde.
- **Verificación visual** en el navegador a 1440 px y 375 px: login, verificación del código, dashboard, movimientos, panel lateral, configuración y menú en el celular.
- **E2E real de la recuperación de contraseña** contra mailpit: el enlace llega, la contraseña vieja deja de servir y la nueva funciona.

## Archivos creados o modificados (rediseño y casos agregados)
- `docs/adr/0012-ux-ui-y-casos-agregados.md`.
- `docs/PLAN.md`: tabla de cambios respecto del TP y nota en la Fase 7.
- `backend/`:
  - `alembic/versions/0004_recuperacion.py`.
  - `app/models/auth.py`: `PropositoToken`.
  - `app/services/auth.py`: recuperación, cambio de contraseña, perfil y reenvío del código.
  - `app/services/movimientos.py`: `condiciones_de`, `q`, `moneda`, totales y exportación.
  - `app/services/resumen.py` y `app/services/exportar.py`.
  - `app/api/auth.py`, `app/api/me.py` y `app/api/movimientos.py`.
  - `app/schemas/auth.py` y `app/schemas/finanzas.py`.
  - `app/core/mensajes.py`, `app/core/rate_limit.py` y `app/email/plantillas.py`.
  - `pyproject.toml`: ruff exime de S105 a `mensajes.py` y `rate_limit.py`.
  - `tests/test_cuenta_usuario.py` y `tests/test_resumen_exportar.py`; `tests/test_migrations.py` pasa a la revisión `0004`.
- `frontend/`:
  - `package.json`: agrega lucide-react y @fontsource-variable/inter.
  - `src/index.css`: reescrito.
  - `src/App.tsx`: rutas, layouts y redirecciones.
  - `src/layout/`: `AppLayout`, `AuthLayout` y `MonedaContext`.
  - `src/components/`: `ui.tsx`, `graficos.tsx`, `MovimientoForm.tsx`, `RequisitosPassword.tsx` y `Aviso.tsx`.
  - `src/pages/`: `DashboardPage`, `MovimientosPage`, `ConfiguracionPage` y `RecuperarPage`; se reescriben `LoginPage`, `RegistroPage`, `ActivarPage` y `HealthPage`.
  - Se eliminaron `InicioPage`, `BalancesPage`, `CuentasPage`, `NuevoMovimientoPage` e `HistoricoPage`.
  - `src/auth/`: `AuthContext` (agrega `actualizarUsuario`) y `RutaProtegida`.
  - `src/api/client.ts`: endpoints nuevos y descarga autenticada del CSV.
  - `src/utils/formato.ts`: formatos compacto y de fecha corta.
  - Tests: `App.test.tsx` (nuevo), `LoginPage.test.tsx` y `test/utils.tsx`.

## Archivos creados o modificados (Fase 3)
- Raíz:
  - `.env.example`: agrega `DEV_SEED_PASSWORD`.
  - `README.md`: documenta `seed-dev.ps1`.
- `scripts/`:
  - `dev.ps1`: genera `DEV_SEED_PASSWORD` cumpliendo la política de contraseñas.
  - `seed-dev.ps1`: nuevo.
- `docs/adr/0011-modelo-finanzas.md`.
- `backend/`:
  - `pyproject.toml` y `uv.lock`: agregan `tzdata`; ruff exime de S311 a los tests y al seed.
  - `alembic/versions/0003_finanzas.py`.
  - `app/models/finanzas.py` y `app/models/__init__.py`.
  - `app/core/`: `mensajes.py` (mensajes de CU-01–04, 10, 11, 14 y cuentas), `tiempo.py` (zona horaria argentina) y `errors.py` (mensaje del 422 según el formulario).
  - `app/services/`: `saldos.py`, `cuentas.py`, `movimientos.py`, `balances.py`.
  - `app/schemas/finanzas.py`.
  - `app/api/`: `deps.py`, `cuentas.py`, `movimientos.py`.
  - `app/main.py`.
  - `app/scripts/seed_dev.py`.
  - `tests/`:
    - `conftest.py`: limpieza con DELETE que preserva las categorías del sistema y helpers `Api`, `api` y `otro`.
    - `test_cuentas.py`, `test_movimientos.py`, `test_historico_balances.py`.
    - `test_migrations.py`: actualizado a la revisión `0003`.
- `frontend/src/`:
  - `api/client.ts`: tipos y endpoints de finanzas, más PATCH y DELETE.
  - `utils/formato.ts` y `hooks/useCarga.ts`.
  - `App.tsx`: rutas y barra de navegación.
  - `index.css`.
  - `pages/`: `InicioPage`, `BalancesPage`, `CuentasPage`, `NuevoMovimientoPage` e `HistoricoPage`, más los tests `Finanzas.test.tsx` y `LoginPage.test.tsx`.
  - `test/utils.tsx`: el mock admite query string y agrega datos de sesión de ejemplo.

## Pendiente para el siguiente paso
1. **Commit de la Fase 4 y push**, si el usuario lo aprueba.
2. **Fase 5 (CU-09 proyección y CU-06 alertas · H0009–H0013):** leer los CU y las Tablas 8 a 14; proyección a 1, 3 y 6 meses (los AJUSTE se excluyen), job nocturno, motor de alertas con severidad, correo y avisos en la app; reporte de MAE y MAPE (D5). Hay que planificar y esperar la aprobación.
3. **(Hecho) Fase 4 (NLP, CU-05 · H0006–H0008):**
   - Leer CU-05 y las Tablas 6 y 7 (ReglaCategorizacion y CategorizacionAutomatica).
   - Plan: dataset sintético, TF-IDF + regresión logística, reglas con prioridad, respaldo en "Otros", reclasificación manual e importación del CSV etiquetado.
   - En el punto de integración, `movimientos.registrar` hoy asigna "Otros" cuando falta la categoría (`_resolver_categoria`); ahí se va a enchufar el clasificador.
   - Hay que planificar y esperar la aprobación.
4. **Fase 1 (diferida):** retomar el plan presentado en la sesión 2 cuando el usuario quiera desplegar.

## Decisiones técnicas tomadas
| ID | Decisión |
|----|----------|
| D1–D9 | Aprobadas (`docs/adr/0001`–`0009`). D4 implementada en la Fase 3 |
| F0-1…F0-8 | uv; baseline vacía; nginx como única entrada; CI desde la Fase 0; migraciones al arrancar; tests contra `fluxus_test`; vitest 3; polling en dev |
| F1 | Fase 1 diferida |
| F2-1…F2-7 | Identidad según el ADR-0010 |
| F3-1 | Saldos por cuenta y moneda (`saldo_cuenta`), con UPSERT atómico |
| F3-2 | Tipos INGRESO, GASTO y AJUSTE; TRANSFERENCIA diferida |
| F3-3 | Borrado físico de movimientos, con reversión del saldo y auditoría sin montos |
| F3-4 | CU-04 A1 hace rollback completo (sin movimiento "pendiente") |
| F3-5 | Advertencia CU-03 A2 solo fuera de tarjetas de crédito; la alerta persistente llega en la Fase 5 |
| F3-6 | Categoría manual con "Otros" por defecto hasta la Fase 4 |
| F3-7 | Gestión de cuentas agregada; archivar exige saldo cero |
| F3-8 | Retroactivos con confirmación; fechas futuras rechazadas; "hoy" en hora argentina |
| F3-9 | Seed sintético solo en dev |
| F3-10 | Montos en JSON como texto; entrada estricta (texto o número, nunca booleano); coma o punto decimal |
| U-1 | La parte visual de la Fase 7 se adelanta: diseño tomado de los prototipos (ADR-0012) |
| U-2 | CU-16, CU-17 y CU-18 agregados, más el reenvío del código en CU-13 |
| U-3 | No se muestran datos inventados: Simulador y Alertas aparecen como "Pronto"; las tarjetas de riesgo y proyección llegan con las Fases 5 y 6 |
| U-4 | Solo tema claro; gráficos en SVG propio; Inter servida desde la app; íconos lucide |
| U-5 | CSV con `;`, coma decimal y BOM, con protección contra inyección de fórmulas |
| U-6 | Restablecer la contraseña activa una cuenta pendiente; cambiarla cierra las otras sesiones |
| I-1 | CU-19: importación en dos pasos sin estado, todo o nada, como un lote que se puede deshacer (ADR-0013) |
| I-2 | Duplicados destildados por defecto; categoría desconocida → "Otros"; `10,555` se interpreta como miles |
| I-3 | Solo .csv y .xlsx; 2 MB y 5.000 filas; sin fórmulas ni macros; auditoría solo con la cantidad |
| N-1 | CU-05: reglas → historial → modelo (umbral 0,55) → Otros; lo manual nunca se pisa (ADR-0014) |
| N-2 | Un modelo global entrenado con un dataset sintético al construir la imagen; el `.joblib` no se versiona; los informes sí |
| N-3 | H0008: test ≥ 85 % en comercios no vistos más "precisión observada" en uso real; la validación con datos reales queda a cargo del usuario |
| N-4 | Tablas 6 y 7 implementadas (7 con `movimiento_id`, `metodo` y `corregida`); la Tabla 8 queda para la Fase 5 |

## Errores conocidos / notas
- **Docker Desktop está instalado por usuario** (`%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`). Una terminal vieja puede no encontrar `docker`.
- **Texto del TP:** el PDF no tiene capa que el Read pueda mostrar sin poppler. Para consultarlo, se extrae a texto con `pypdf` en un contenedor `python:3.12-slim`, escribiendo en el scratchpad. Ese texto no se commitea.
- **Dos pestañas haciendo refresh en el mismo instante** pueden cerrar la sesión por la detección de reúso. Se revisa en la Fase 7.
- **Rate limit en memoria:** con más de una instancia de la API hay que moverlo a Redis o a Postgres.
- **Cuentas archivadas:** no aparecen en los balances (por eso se exige saldo cero) y siguen en el histórico.
- **Histórico paginado por offset:** alcanza para un usuario. Si el volumen crece, conviene pasar a paginado por keyset.
- **Advertencia de deprecación de Starlette** sobre `httpx` en el TestClient: no afecta a los tests.
- **Riesgos abiertos del plan:** R1, R3 y R6, los tres relevantes al desplegar.
