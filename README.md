# Fluxus

App web de finanzas personales: carga de movimientos, categorización automática de gastos (NLP), proyección del saldo de cierre de mes, alertas de quiebre de caja y un simulador what-if.

MVP multiusuario y no comercial (ADR-0018), también de portfolio, autohosteado (Oracle Cloud Always Free y/o una PC con Docker). Ver [`docs/PLAN.md`](docs/PLAN.md) y [`ESTADO_PROYECTO.md`](ESTADO_PROYECTO.md).

## Stack
- **Backend:** Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · Pydantic v2 · uv
- **ML:** scikit-learn
- **Frontend:** React · Vite · TypeScript
- **Base de datos:** PostgreSQL 16
- **Orquestación:** Docker Compose (`compose.yml` + overlays)

## Requisitos
- Docker Desktop con WSL2 (abierto y corriendo)
- Git
- PowerShell

## Desarrollo
```powershell
./scripts/dev.ps1          # levanta todo (crea .env la primera vez)
./scripts/dev.ps1 -Down    # apaga los contenedores
./scripts/dev.ps1 -Reset   # apaga y BORRA la base local (pide confirmación)
./scripts/test.ps1         # lint + tests de backend y frontend
./scripts/seed-dev.ps1     # carga datos SINTÉTICOS (usuario dev@example.com, clave en .env)
```

| Servicio | URL |
|---|---|
| Web (Vite) | http://localhost:5173 |
| API | http://localhost:8000/api/health · docs en http://localhost:8000/api/docs |
| Mailpit (correo de prueba) | http://localhost:8025 |

Postgres no publica puertos: solo es accesible desde la red interna de Compose.

## Pruebas E2E
```powershell
./scripts/e2e.ps1                       # todas las pruebas E2E (Playwright)
./scripts/e2e.ps1 tests/auth.spec.ts    # una sola
./scripts/e2e.ps1 -Keep                 # deja el stack levantado para inspeccionarlo
```
- Corren contra el **build de producción** en un stack aislado (`compose.e2e.yml`, proyecto `fluxus-e2e`), con mailpit y Playwright en contenedores.
- No publican puertos ni tocan la base de desarrollo, y no hace falta Node en Windows.
- Cada prueba crea su propio usuario sintético.
- El informe queda en `e2e/playwright-report/index.html`.
- La primera corrida baja la imagen de Playwright (unos 2 GB).
- Detalles en [ADR-0017](docs/adr/0017-pruebas-e2e.md). En el servidor o en el CI: `scripts/e2e.sh`.

## Estructura
```
backend/    API FastAPI, worker, migraciones Alembic, tests
frontend/   React + Vite + TS (nginx en producción)
ml/         entrenamiento y modelos
infra/      configuración de Postgres, Caddy, cloudflared
e2e/        pruebas E2E con Playwright (scripts/e2e.ps1)
scripts/    dev.ps1, test.ps1, e2e.ps1 (y scripts de servidor en fases siguientes)
docs/       plan, ADRs y especificación del TP
```

## Importar movimientos
Desde **Movimientos → Importar** se puede subir un CSV o un Excel (.xlsx) con al menos las columnas *Fecha* y *Monto* (o *Débito*/*Crédito*). Hay una plantilla de ejemplo en el mismo panel, y el archivo de *Exportar CSV* se puede volver a importar. Cada importación se puede deshacer completa.

## Datos
Nunca se commitean datos financieros reales (del autor ni de ningún usuario). Los tests y la demo usan datos sintéticos.

## Privacidad y cuentas
- **Registro:** exige aceptar los términos y la política de privacidad (`/terminos`, `/privacidad`). Los textos son una base que el responsable del sitio tiene que revisar antes de publicar (`frontend/src/legal/textos.ts`). Si cambian, hay que subir `TERMINOS_VERSION` ahí y en `backend/app/core/legal.py`.
- **Configuración → Privacidad:**
  - Descargar todos los datos en JSON.
  - Eliminar la cuenta (CU-15): contraseña y código por correo. El borrado es definitivo y la auditoría queda anónima.
- **Cuentas sin activar:** se borran solas a los 7 días.

## Operación multiusuario
- **Cuotas por usuario** (`.env`): `CUOTA_CUENTAS=20`, `CUOTA_MOVIMIENTOS=50000`, `CUOTA_REGLAS=200` y `CUOTA_ESCENARIOS=50`. Al superarlas, la app avisa y no guarda nada. Una importación que no entra completa se rechaza entera.
- **Cerrar el registro:** `REGISTRO_ABIERTO=false`. Los que ya tienen cuenta siguen entrando con normalidad.
- **Administrador:** la persona se registra y activa la cuenta como cualquier usuario, y después se la promueve desde el servidor:

  ```powershell
  ./scripts/crear-admin.ps1 -Email persona@ejemplo.com
  ```

  En el servidor: `scripts/crear-admin.sh persona@ejemplo.com oracle`.

  En **Administración** ve métricas agregadas y la lista de usuarios (email, estado, fechas y cantidades; nunca montos ni movimientos), y puede suspender o reactivar cuentas. Suspender cierra todas las sesiones de ese usuario y le avisa por correo.
- **Prueba de carga** (no corre en CI): crea usuarios sintéticos con 12 meses de historia en un stack aislado y corre k6.

  ```powershell
  ./scripts/carga.ps1 -Vus 50 -Duracion 4m
  ```

  Umbrales: dashboard p95 < 5 s; registrar un gasto y simular, p95 < 3 s; errores < 1 %. Último reporte: [docs/reportes/carga-fase9.md](docs/reportes/carga-fase9.md).

## Uso personal
Para usar Fluxus con tus datos, en tu PC y tu celular, sin publicarlo en internet: [docs/uso-personal.md](docs/uso-personal.md).

## Despliegue
Producción en Oracle (Caddy + HTTPS) y respaldo en casa (Cloudflare Tunnel). Guía paso a paso en [docs/despliegue.md](docs/despliegue.md), decisiones en el [ADR-0020](docs/adr/0020-despliegue.md) y revisión de seguridad en [docs/reportes/owasp-fase10.md](docs/reportes/owasp-fase10.md).

Las migraciones tienen que ser **compatibles con la versión anterior** de la app: el rollback no deshace la base.
