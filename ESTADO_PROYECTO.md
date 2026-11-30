# ESTADO_PROYECTO.md — Fluxus

_Última actualización: 30/11/2026 · Sesión 2 (Fase 0: esqueleto)_

## Estado general
**Fase actual:** Fase 0 **terminada**, con los tests en verde. Los cambios están en el staging de git y **todavía no hay commit inicial**: se espera la aprobación del usuario. La próxima fase es la 1 (prueba de despliegue en casa y en Oracle).

## Tareas completadas
### Sesión 1
- Análisis del TP (Entrega Final v2.1), evaluación del hosting y plan (`docs/PLAN.md`).

### Sesión 2 — Fase 0
- El usuario aprobó el plan y las decisiones D1–D9. `docs/PLAN.md` pasó a la v1.1 (aprobado).
- Se creó el repo git (rama `main`, `core.autocrlf=false`), por ahora sin commits.
- Se escribieron los ADRs 0001–0009 (uno por decisión) y la plantilla `0000`.
- Backend con FastAPI:
  - `/api/health/live` responde sin consultar la base; `/api/health` hace `SELECT 1` y devuelve 503 si la base no responde.
  - Config con pydantic-settings, logs JSON y worker APScheduler con un heartbeat por minuto.
  - Alembic con la revisión `0001_baseline` (vacía) y convención de nombres para los constraints.
- Frontend con Vite, React y TS: una página de salud ("API ok / DB ok") y un cliente de API mínimo.
- Orquestación: `compose.yml` (db, api, worker, web) y `compose.dev.yml` (hot reload, mailpit, puertos solo en 127.0.0.1).
- Scripts `scripts/dev.ps1` y `scripts/test.ps1`, y la CI básica en `.github/workflows/ci.yml`.
- **Verificado contra el criterio de cierre:**
  - `dev.ps1 -Detach` levanta los 5 servicios healthy.
  - `/api/health` devuelve `{"status":"ok","db":"ok"}`, también a través del proxy de Vite (5173).
  - Postgres no publica puertos.
  - Existe la base `fluxus_test`.
  - El worker escribe el heartbeat en los logs.
  - `test.ps1` da todo verde: backend con ruff y 8 tests de pytest; frontend con eslint, tsc y 3 tests de vitest (además, el build compila).
  - `docker compose config` valida con el archivo base y con el overlay de desarrollo.
  - En el index de git no queda ningún archivo con CRLF (R5).
- **CI:** escrita, pero todavía no se ejecutó, porque el repo no tiene remoto en GitHub.

## Archivos creados o modificados (sesión 2)
- Raíz: `.gitignore`, `.gitattributes`, `.editorconfig`, `.env.example`, `README.md`, `compose.yml`, `compose.dev.yml`.
- `docs/`:
  - `PLAN.md` (pasó a la v1.1)
  - `adr/0000`–`0009`
  - `especificacion/README.md`
- `backend/`:
  - Raíz: `pyproject.toml`, `uv.lock`, `Dockerfile` (targets `dev` y `prod`), `.dockerignore`, `alembic.ini`
  - `alembic/`: `env.py`, `script.py.mako`, `versions/0001_baseline.py`
  - `app/`: `main.py`, `config.py`, `db.py`, `logging_config.py`, `api/health.py`, `jobs/worker.py`
  - Paquetes vacíos en `app/`: `models/`, `schemas/`, `services/`, `security/`, `ml/`, `email/`
  - `tests/`: `conftest.py`, `test_config.py`, `test_health.py`, `test_migrations.py`
- `frontend/`:
  - Build y config: `package.json`, `package-lock.json`, `vite.config.ts`, los tres `tsconfig*.json`, `eslint.config.js`
  - Imagen y servidor: `Dockerfile` (targets `dev`, `build` y `prod`), `nginx.conf`
  - Página: `index.html`, `public/favicon.svg`
  - `src/`: `main.tsx`, `index.css`, `api/client.ts`, `pages/HealthPage(.test).tsx`, `setupTests.ts`
- `infra/postgres/init/01-test-db.sh`
- `ml/`: `README.md`, `data/.gitkeep`, `models/.gitkeep`
- `scripts/dev.ps1`, `scripts/test.ps1`
- `.github/workflows/ci.yml`

## Pendiente para el siguiente paso
1. **Commit inicial**, si el usuario lo aprueba (el staging ya está listo: 75 archivos, sin `.env` ni `node_modules`).
2. **Prerequisitos que resuelve el usuario:**
   - Crear el repo en GitHub y conectar el remoto (así corre la CI).
   - Copiar el PDF del TP a `docs/especificacion/`.
   - Abrir la cuenta de Oracle Cloud.
   - Decidir el dominio y el proveedor de correo.
3. **Fase 1:**
   - Planificar en detalle y esperar la aprobación.
   - Escribir `compose.home.yml` (cloudflared) y `compose.oracle.yml` (Caddy y backup).
   - Configurar el build multi-arquitectura con buildx y publicarlo en GHCR (`release.yml`).
   - Escribir `infra/oracle/setup-vm.sh` y medir latencia, RAM y mantenimiento para elegir el entorno productivo.

## Decisiones técnicas tomadas
| ID | Decisión |
|----|----------|
| D1–D9 | **Aprobadas** (ver la tabla de la sesión 1 en `docs/PLAN.md` y `docs/adr/`) |
| F0-1 | uv para las dependencias de Python (`uv.lock`); uv 0.5.11 fijado en el Dockerfile y en la CI |
| F0-2 | Migración inicial vacía (`0001_baseline`); cada fase agrega sus tablas |
| F0-3 | El servicio `web` (nginx-unprivileged, puerto 8080) es la única puerta de entrada y hace de proxy de `/api` hacia `api:8000` |
| F0-4 | CI básica (lint + tests) adelantada a la Fase 0 |
| F0-5 | La API aplica `alembic upgrade head` al arrancar; el worker espera a que la API esté healthy |
| F0-6 | Los tests corren contra Postgres real (`fluxus_test`), nunca contra la base de desarrollo; el override se hace con `DATABASE_URL_OVERRIDE` |
| F0-7 | vitest 3 (la versión 2 trae vite 5 y choca con vite 6) |
| F0-8 | En desarrollo hay polling (`WATCHFILES_FORCE_POLLING`, `VITE_POLLING`), porque los archivos se montan desde `E:\` |

## Errores conocidos / notas
- **Docker Desktop se reinstaló en una ubicación por usuario:** `%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`. Las terminales abiertas antes del cambio pueden no encontrar `docker`; alcanza con abrir una terminal nueva. La ruta vieja (`C:\Program Files\Docker\...`) ya no existe.
- **PowerShell 5.1:** cuando se redirige, convierte en errores lo que docker escribe en stderr. Los scripts usan `$ErrorActionPreference = 'Continue'` al llamar a docker.
- **Advertencia de Starlette** sobre `httpx` en el TestClient (deprecación): no afecta a los tests; se revisa al actualizar dependencias.
- **En desarrollo, el contenedor `web` (Vite) corre como root,** porque necesita escribir en `node_modules/.vite`. En producción usa nginx sin privilegios.
- Riesgos abiertos del plan: R1 (capacidad ARM en Oracle), R3 (la PC de casa se apaga) y R6 (entregabilidad del correo).
