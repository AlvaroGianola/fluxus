# ESTADO_PROYECTO.md — Fluxus

_Última actualización: 30/11/2026 · Sesión 2 (Fases 0, 2 y 3)_

## Estado general
**Fase actual:** Fase 3 (cuentas, movimientos y balances) **terminada**, con los tests en verde. **Todavía no tiene commit:** se espera el OK del usuario.

- Fase 0: terminada (commit `ade3125`).
- Fase 2: terminada (commit `cffa99e`, en `origin/main`, CI de GitHub en verde).
- **Fase 1: diferida** por decisión del usuario. Se desarrolla e itera en local; el usuario se encarga más adelante del despliegue.
- **Próxima:** Fase 4 (NLP: categorización automática, CU-05 · H0006–H0008). Hay que planificarla y esperar la aprobación.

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
1. **Commit de la Fase 3 y push**, si el usuario lo aprueba.
2. **Fase 4 (NLP, CU-05 · H0006–H0008):**
   - Leer CU-05 y las Tablas 6 y 7 (ReglaCategorizacion y CategorizacionAutomatica).
   - Plan: dataset sintético, TF-IDF + regresión logística, reglas con prioridad, respaldo en "Otros", reclasificación manual e importación del CSV etiquetado.
   - En el punto de integración, `movimientos.registrar` hoy asigna "Otros" cuando falta la categoría (`_resolver_categoria`); ahí se va a enchufar el clasificador.
   - Hay que planificar y esperar la aprobación.
3. **Fase 1 (diferida):** retomar el plan presentado en la sesión 2 cuando el usuario quiera desplegar.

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

## Errores conocidos / notas
- **Docker Desktop está instalado por usuario** (`%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`). Una terminal vieja puede no encontrar `docker`.
- **Texto del TP:** el PDF no tiene capa que el Read pueda mostrar sin poppler. Para consultarlo, se extrae a texto con `pypdf` en un contenedor `python:3.12-slim`, escribiendo en el scratchpad. Ese texto no se commitea.
- **Dos pestañas haciendo refresh en el mismo instante** pueden cerrar la sesión por la detección de reúso. Se revisa en la Fase 7.
- **Rate limit en memoria:** con más de una instancia de la API hay que moverlo a Redis o a Postgres.
- **Cuentas archivadas:** no aparecen en los balances (por eso se exige saldo cero) y siguen en el histórico.
- **Histórico paginado por offset:** alcanza para un usuario. Si el volumen crece, conviene pasar a paginado por keyset.
- **Advertencia de deprecación de Starlette** sobre `httpx` en el TestClient: no afecta a los tests.
- **Riesgos abiertos del plan:** R1, R3 y R6, los tres relevantes al desplegar.
