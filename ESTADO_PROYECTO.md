# ESTADO_PROYECTO.md — Fluxus

_Última actualización: 30/11/2026 · Sesión 2 (Fases 0 y 2)_

## Estado general
**Fase actual:** Fase 2 (identidad) **terminada**, con los tests en verde. **Todavía no tiene commit:** se espera el OK del usuario.

- Fase 0: terminada (commit `ade3125`, en `origin/main`, CI de GitHub en verde).
- **Fase 1: diferida** por decisión del usuario. Se desarrolla e itera en local, y el usuario se encarga más adelante del despliegue (Oracle o casa).
- **Próxima:** Fase 3 (cuentas y movimientos). Hay que planificarla y esperar la aprobación.

Remoto: https://github.com/AlvaroGianola/fluxus (**público**). El PDF del TP está en `docs/especificacion/` y queda ignorado por git porque tiene datos personales.

## Tareas completadas
### Sesión 1
- Análisis del TP (Entrega Final v2.1), evaluación del hosting y plan (`docs/PLAN.md`).

### Sesión 2 — Fase 0 (esqueleto)
- Plan v1.1 aprobado, ADRs 0001–0009, repo git y remoto en GitHub con la CI.
- Backend con FastAPI (`/api/health` y `/api/health/live`), worker APScheduler y Alembic.
- Frontend con Vite, React y TS.
- `compose.yml` y `compose.dev.yml`, con los scripts `dev.ps1` y `test.ps1`.

### Sesión 2 — Fase 2 (identidad: CU-12, CU-13 · H0001, H0002)
- **Modelo:** migración `0002` con `usuario`, `token_verificacion`, `codigo_otp`, `sesion_refresh` y `auditoria`. Los agregados respecto del TP están en el ADR-0010.
- **API `/api/auth`:**
  - `registro`, `registro/reenviar`, `activar`
  - `login`, `login/verificar`
  - `refresh`, `logout`
  - Más `GET /api/me`.
  - Todos usan los mensajes textuales del TP, en `app/core/mensajes.py`.
- **Seguridad:**
  - argon2id para las contraseñas; OTP de 6 dígitos con HMAC, que vence a los 10 minutos y es de un solo uso.
  - Bloqueo de 15 minutos tras 5 fallos, sumando contraseña y OTP.
  - JWT de 15 minutos y refresh de 7 días, rotativo y con detección de reúso, en una cookie `httpOnly` + `Secure` + `SameSite=Strict`, más la cabecera CSRF.
  - Rate limiting con slowapi, RBAC con `require_roles` y auditoría con lista blanca.
  - Docs de la API apagadas fuera de dev; la app exige secretos de 32 caracteres o más.
- **Worker:** limpieza diaria (03:30) de tokens vencidos.
- **Frontend:** páginas de Registro, Activar, Login (credenciales y luego el código) e Inicio (protegida), con React Router y un AuthContext. El token vive en memoria y los refresh se encolan (no se pisan entre sí).
- **Tests:**
  - Backend: 72 tests, que cubren todos los cursos normales y alternativos, la sesión, el RBAC, la auditoría, el rate limit y la sincronía entre modelos y migraciones.
  - Frontend: 19 tests.
- **Verificación manual en el stack de dev:**
  - E2E por API contra mailpit: 13 pasos OK.
  - En el navegador integrado: registro, enlace de activación, login, OTP, recarga con recuperación de la sesión (un solo refresh) y logout.
  - La auditoría quedó sin falsos `REFRESH_REUSO`.

## Archivos creados o modificados (Fase 2)
- `.gitignore`: agrega el PDF del TP.
- `.env.example`: agrega `APP_PUBLIC_URL`, `OTP_SECRET`, `JWT_ACCESS_MINUTES`, `REFRESH_DAYS`, `COOKIE_SECURE`, `RATE_LIMIT_ENABLED`, `SMTP_STARTTLS` y `SMTP_TIMEOUT`.
- `scripts/dev.ps1`:
  - Agrega al `.env` existente las variables que falten, sin pisar las que ya están, y genera los secretos.
  - Usa `--renew-anon-volumes`, para que las dependencias nuevas del frontend aparezcan solas.
- `docs/PLAN.md`: Fase 1 marcada como diferida.
- `docs/adr/0010-modelo-identidad.md`.
- `backend/`:
  - `pyproject.toml` y `uv.lock`: agregan argon2-cffi, pyjwt, slowapi y email-validator.
  - `alembic.ini`: agrega `path_separator`.
  - `alembic/versions/0002_identidad.py`.
  - `app/config.py`: settings nuevos y validación de los secretos.
  - `app/main.py`.
  - `app/core/`: `clock.py`, `errors.py`, `mensajes.py`, `rate_limit.py`.
  - `app/models/`: `usuario.py`, `auth.py`, `auditoria.py`, `__init__.py`.
  - `app/security/`: `passwords.py`, `tokens.py`, `deps.py`.
  - `app/email/`: `mailer.py`, `plantillas.py`.
  - `app/services/`: `auth.py`, `auditoria.py`.
  - `app/schemas/auth.py`.
  - `app/api/`: `auth.py`, `me.py`.
  - `app/jobs/worker.py`.
  - `tests/`:
    - `conftest.py`: reloj congelado, mailer falso, helpers de flujo y truncado entre tests.
    - `test_auth_registro.py`, `test_auth_login.py`, `test_auth_sesion.py`, `test_seguridad.py`.
    - `test_config.py` y `test_migrations.py`.
- `frontend/`:
  - `package.json` y `package-lock.json`: agregan react-router-dom.
  - `src/`: `App.tsx`, `main.tsx` e `index.css`.
  - `src/api/client.ts`.
  - `src/auth/`: `AuthContext.tsx`, `useAuth.ts`, `RutaProtegida.tsx`, `politica.ts`.
  - `src/components/Aviso.tsx`.
  - `src/pages/`: Registro, Activar, Login e Inicio, cada una con su `.test.tsx` salvo Inicio.
  - `src/test/utils.tsx`.

## Pendiente para el siguiente paso
1. **Commit de la Fase 2 y push**, si el usuario lo aprueba.
2. **Fase 3:** cuentas y movimientos, balances por cuenta y moneda, histórico con filtros, edición auditada y chequeo de propiedad (CU-01–04, 10, 11 y 14 · H0003–H0005). Hay que leer esos CU del PDF, planificar y esperar la aprobación. Tener en cuenta D4 (una sola tabla `movimiento`) y la Tabla 2 (CuentaUsuario).
3. **Fase 1 (diferida):** cuando el usuario quiera desplegar, retomar el plan que se presentó en la sesión 2 (overlays home/oracle, buildx, GHCR, `setup-vm.sh`, smoke test).

## Decisiones técnicas tomadas
| ID | Decisión |
|----|----------|
| D1–D9 | Aprobadas (ver `docs/adr/0001`–`0009`) |
| F0-1…F0-8 | uv; baseline vacía; nginx como única entrada; CI desde la Fase 0; migraciones al arrancar la API; tests contra `fluxus_test`; vitest 3; polling en dev |
| F1 | Fase 1 diferida: primero desarrollo local |
| F2-1 | Modelo de identidad y sesión según el ADR-0010 (estado PENDIENTE_VALIDACION, `bloqueado_hasta`, `rol`, 3 tablas auxiliares) |
| F2-2 | Se mantiene el mensaje A2 del TP (revela un email existente), mitigado con rate limiting |
| F2-3 | Los fallos de OTP suman al mismo contador de 5 intentos que los de contraseña |
| F2-4 | El RBAC usa el rol de la base, no el del token |
| F2-5 | Errores de la API con el formato `{codigo, mensaje}`; en el 422 se devuelven los nombres de los campos, nunca sus valores |
| F2-6 | Reloj inyectable (`app/core/clock.py`) para probar los vencimientos |
| F2-7 | Correo sincrónico con timeout, para poder detectar el A3 del CU-12 |

## Errores conocidos / notas
- **Docker Desktop está instalado por usuario** en `%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`. Una terminal abierta antes de la reinstalación puede no encontrar `docker`; alcanza con abrir una nueva.
- **Fallo encontrado y resuelto:** compose reutilizaba el volumen anónimo de `node_modules` y Vite daba 500 por la dependencia nueva. `dev.ps1` ahora renueva los volúmenes anónimos al levantar.
- **Dos pestañas haciendo refresh en el mismo instante** pueden cerrar la sesión por la detección de reúso. Es aceptable por ahora; se revisa en la Fase 7.
- **Rate limit en memoria:** si algún día hay más de una instancia de la API, hay que moverlo a Redis o a Postgres.
- **Advertencia de deprecación de Starlette** sobre `httpx` en el TestClient: no afecta a los tests.
- **En dev, el contenedor `web` corre como root,** porque Vite escribe en `node_modules/.vite`.
- **Riesgos abiertos del plan:** R1 (ARM en Oracle), R3 (la PC de casa se apaga) y R6 (entregabilidad del correo), los tres relevantes recién al desplegar.
