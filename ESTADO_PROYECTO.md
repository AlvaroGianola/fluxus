# ESTADO_PROYECTO.md — Fluxus

_Última actualización: 10/12/2026 · Sesión 2 (Fases 0, 2 a 9 y 10A)_

## Estado general
**Último trabajo:** Fluxus privado en la PC del autor (ADR-0021, guía en `docs/uso-personal.md`). **Cambio de rumbo:** no se publica en internet; 10B y 10C quedan en espera. Nuevos: `compose.personal.yml`, `scripts/personal.ps1`, entorno `personal` en `config.py`, copia de backups a una carpeta (`BACKUP_COPIA`). Instalado y con backup probado.

Antes: Fase 10A, despliegue sin cuentas (ADR-0020). Producción elegida: Oracle. Overlays, backups cifrados, deploy con rollback, monitoreo, CSP/HSTS y ZAP, todo ensayado en la PC. Tests en verde: backend 426, frontend 82 y E2E 19. Faltan 10B y 10C.

Antes: Fase 9, operación multiusuario (ADR-0019). Cuotas, registro cerrado, rol ADMIN, IP real detrás de nginx, gracia del refresh y prueba de carga (50 usuarios: todos los umbrales cumplidos, 0 errores). Tests en verde: backend 399, frontend 82 y E2E 16. En `origin/main` (`5b5041a`), CI en verde.

Antes: Fase 8 (`5c2ef05`, en `origin/main`): **el alcance pasa a un MVP multiusuario** (ADR-0018). CU-15 (eliminar la cuenta con contraseña y código), términos y privacidad versionados, exportación completa de los datos, purga de cuentas sin activar y barrido de aislamiento entre usuarios. Tests en verde: backend 373, frontend 75 y E2E 14. Con commit en `main` (sin push).

Antes: Fase 7 (`8b787b9`, en `origin/main`); Fase 6 (`074b9a2`, en `origin/main`); Fase 5 (`b3e7115`, en `origin/main`); Fase 4 (`17ca440`, en `origin/main`, CI en verde); CU-19, importación desde CSV o Excel (`60c7d96`); rediseño de la UI y CU-16, CU-17 y CU-18 (`92aba35`).

- Fase 0: terminada (commit `ade3125`).
- Fase 2: terminada (commit `cffa99e`, en `origin/main`, CI de GitHub en verde).
- Fase 3: terminada (commit `3ce751e`, en `origin/main`).
- **Parte visual de la Fase 7: adelantada** (ADR-0012). La Fase 7 queda reducida a las tarjetas prospectivas, el centro de alertas, el simulador y las pruebas E2E.
- **Fase 1: diferida** por decisión del usuario. Se desarrolla e itera en local; el usuario se encarga más adelante del despliegue.
- **Fase 4:** terminada (`17ca440`).
- **Fase 5:** terminada (`b3e7115`).
- **Fase 6:** terminada (`074b9a2`).
- **Fase 7:** terminada (`8b787b9`).
- **Fase 8:** terminada (`5c2ef05`, en `origin/main`).
- **Fase 9:** terminada (`5b5041a`, en `origin/main`).
- **Fase 10A:** terminada (commit en `main`, sin push).
- **Próximas:** demo local (ADR-0021). En espera: Fase 10B y 10C.

Remoto: https://github.com/AlvaroGianola/fluxus (**público**). El PDF del TP está en `docs/especificacion/` y queda ignorado por git porque tiene datos personales. El texto extraído para consultarlo se puede regenerar con pypdf en un contenedor; ver la sección de notas.

## Tareas completadas
### Sesión 2 — Fase 10A: despliegue sin cuentas (ADR-0020)
**Archivos nuevos:**
- Entornos: `compose.prod.yml`, `compose.oracle.yml`, `compose.home.yml`, `.env.produccion.example`, `infra/{caddy,nginx,backup,oracle}/`.
- Scripts: `entorno`, `nuevo-entorno`, `deploy`, `deploy-ssh`, `backup`, `restaurar` y `zap` (`scripts/*.sh`). Workflows `release.yml` y `deploy.yml`.
- Backend: `services/monitor.py`, `scripts/{migrar,aplicar_bajas}.py`, migración `0010` (`baja_reciente`), `tests/test_despliegue.py`.
- Frontend y pruebas: `seguridad.conf`, `proxy_api.conf`, `e2e/tests/seguridad.spec.ts`, `compose.zap.yml`, `zap/`.
- Docs: `docs/despliegue.md` (guía), `docs/reportes/owasp-fase10.md`, ADR-0020.

**Cambios de comportamiento:**
- Con `APP_ENV=oracle|home` la API no arranca si la configuración es insegura.
- Términos y privacidad `2026-12-10` (agrega los 14 días de backups): los usuarios los aceptan de nuevo.
- `crear-admin.sh` recibe `oracle|home` en lugar del overlay.

**Errores encontrados y corregidos:** nginx cortaba en 1 MB las planillas (la app permite 2 MB); `/assets/` no llevaba los encabezados de seguridad; el SMTP no verificaba el certificado; un carácter nulo daba 500; los errores de SQL escribían valores en el log.

**Ensayado en la PC:** despliegue, backup roto que bloquea el despliegue, restauración con una cuenta eliminada en el medio, rollback con la base ya migrada (1 minuto), IP real en los dos entornos.

**Sin probar (necesita 10B):** certificado real, SMTP real, copia externa S3, túnel real, `setup-vm.sh`, `release.yml` y `deploy.yml` corriendo en GitHub.

### Sesión 2 — Fase 9: operación multiusuario (ADR-0019)
**Hecho** (backend 399, frontend 82, E2E 16; carga en `docs/reportes/carga-fase9.md`):
- **IP real:** `frontend/nginx.conf` pisa `X-Forwarded-For` con `$remote_addr` y agrega el include vacío `/etc/nginx/real_ip/*.conf` (carpeta `frontend/real_ip/`, copiada en el Dockerfile).
- **Cuotas:** `services/cuotas.py`, enganchado en cuentas, movimientos, importación (el lote entero), reglas y escenarios (simular y crear). 409 `CUOTA_EXCEDIDA`. Variables `CUOTA_*`.
- **Registro cerrado:** `REGISTRO_ABIERTO`, 403 `REGISTRO_CERRADO` y `GET /api/config` público (`api/health.py`).
- **Rol ADMIN:**
  - Migración `0009_operacion` (también agrega `sesion_refresh.rotado_en`).
  - `services/admin.py`, `api/admin.py` y `schemas/admin.py`.
  - Correos `cuenta_suspendida` y `cuenta_reactivada`; `LIMITE_ADMIN`.
  - `app/scripts/crear_admin.py`, `scripts/crear-admin.ps1` y `.sh`.
- **Gracia del refresh:** `auth._en_gracia` y `renovar_sesion` (20 s, `REFRESH_GRACIA_SEGUNDOS`).
- **Frontend:**
  - `pages/AdminPage.tsx` (ruta `/admin`, menú solo para ADMIN).
  - `hooks/useConfigPublica.ts`; Login oculta «Crear cuenta» y Registro avisa cuando está cerrado.
  - `api/client.ts` (`configPublica`, `admin`); `setupTests.ts` reinicia la config entre tests.
- **Tests escritos:**
  - Backend: `tests/test_operacion.py` (cuotas, registro cerrado, admin, gracia, crear_admin, seed_carga). El barrido de `test_aislamiento.py` ahora espera 403 en `/api/admin/*`, y `test_auth_sesion.py` avanza 21 s antes de probar el reúso.
  - Frontend: `AdminPage.test.tsx` y registro cerrado en `RegistroPage.test.tsx`.
  - E2E: `e2e/tests/admin.spec.ts`. `e2e/preparar_admin.py` crea el admin sintético; e2e.sh y e2e.ps1 lo promueven con el script real y controlan la IP falsa (203.0.113.77) en los logs de la API.
- **Carga:** `compose.carga.yml` (k6 0.54.0 + mailpit), `carga/fluxus.js`, `scripts/carga.sh` y `.ps1`, `app/scripts/seed_carga.py` (solo `APP_ENV=carga`).
- **Docs:** ADR-0019, sección «Operación multiusuario» del README y `.env.example`.

**Ajustes al probar:** el test de importación usa la numeración de filas de la planilla (la 1 es el encabezado); el control de IP de e2e.sh/e2e.ps1 usa `127.0.0.1` (dentro del contenedor `localhost` resuelve a IPv6 y nginx escucha en IPv4); `seed_carga.py` se sumó a la excepción S311 de ruff.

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

### Sesión 2 — Fase 8: MVP multiusuario, cuenta y privacidad (CU-15, ADR-0018)
- **Cambio de alcance (02/12/2026, decisión del usuario):** Fluxus pasa a ser un **MVP multiusuario**.
  - Se actualizaron `CLAUDE.md`, `docs/PLAN.md` (v1.2: fases 8 a 11, riesgos R10 a R12) y `README.md`.
  - El ADR-0009 (D9, cuenta demo compartida) queda reemplazado en parte: la demo pasa a ser opcional y por visitante (Fase 11).
- **CU-15, eliminar usuario** (`services/baja.py`, endpoints `POST /api/me/baja`, `/me/baja/confirmar` y `/me/baja/reenviar`):
  - Contraseña actual y después un código de 6 dígitos por correo (con hash, 10 minutos).
  - Bloqueo propio de 15 minutos tras 5 contraseñas incorrectas, que no bloquea el login.
  - El código deja de servir a los 5 intentos. Si vence, se reenvía (hasta 3 veces).
  - Si el correo falla (A6), la API devuelve el `desafio_id` para pedir el reenvío.
  - Borrado físico en una transacción, con la auditoría anonimizada (sin `usuario_id`, `entidad_id` del usuario ni IP).
  - Correo de despedida con el texto del TP. El email queda libre en el momento.
  - El rol `DEMO` no puede eliminar la cuenta.
- **Términos y privacidad:**
  - Páginas públicas `/terminos` y `/privacidad`, con textos base en `frontend/src/legal/textos.ts`.
  - El registro exige `acepta_terminos` y guarda la versión y la fecha.
  - Las cuentas con una versión vieja ven un diálogo bloqueante (aceptar o salir; `POST /api/me/terminos`).
  - La versión (`TERMINOS_VERSION`) está en `backend/app/core/legal.py` y en `frontend/src/legal/textos.ts`. Tienen que coincidir.
- **Exportación completa:** `GET /api/me/exportar` devuelve un JSON con todos los datos del usuario, sin secretos. Se audita, tiene rate limit de 10 por hora y responde con `no-store`.
- **Purga:** job del worker a las 03:45 que borra las cuentas sin activar con más de 7 días.
- **Barrido de aislamiento** (`tests/test_aislamiento.py`): todas las rutas con id del esquema OpenAPI, llamadas por otro usuario, responden 404 y no tocan nada. Si se agrega una ruta nueva sin recurso de prueba, el test falla.
- **Login:** los desafíos OTP ahora tienen `proposito` (`LOGIN` o `BAJA`). El login solo acepta los suyos y no invalida una baja en curso.
- **Frontend:**
  - Configuración tiene una pestaña nueva, **Privacidad**: descargar los datos y eliminar la cuenta (aviso del TP en el diálogo, contraseña y código).
  - Checkbox de términos en el registro.
  - Diálogo `AceptarTerminos` en el layout.
- **Migración `0008`:** `codigo_otp.proposito` e `intentos`; `usuario.baja_intentos`, `baja_bloqueada_hasta`, `terminos_version` y `terminos_aceptados_en`.
- **Tests:**
  - Backend 373 (26 nuevos: `test_baja.py`, `test_privacidad.py` y `test_aislamiento.py`).
  - Frontend 75 (9 nuevos).
  - E2E 14 (nuevo `privacidad.spec.ts`; accesibilidad suma `/terminos`, `/privacidad` y la pestaña Privacidad).

### Sesión 2 — Fase 7: E2E, diálogo de confirmación y cierre del dashboard (CU-08 · H0017, H0018, ADR-0017)
- **Entorno E2E aislado** (`compose.e2e.yml`, `scripts/e2e.ps1` y `scripts/e2e.sh`):
  - Build de producción + mailpit + Playwright 1.52 en el proyecto `fluxus-e2e`.
  - Sin puertos publicados; la base es descartable (`down -v`, sin `fsync`).
  - `.env.e2e` con secretos aleatorios, que se borra al terminar.
  - Rate limit apagado solo ahí.
  - Playwright comparte la red de `web` y entra por `http://localhost:8080`, así que las cookies `Secure` funcionan sin HTTPS.
  - `compose.yml` acepta `FLUXUS_ENV_FILE`.
- **12 pruebas E2E** (`e2e/tests`):
  - Registro, activación, OTP y dashboard vacío (CU-08 A1); OTP incorrecto; CU-16.
  - Cuentas y movimientos con categoría automática, edición y borrado con el diálogo.
  - Importar CSV y deshacer.
  - Alerta crítica: campana, correo, leída y resuelta.
  - Simulador con comparación y recomendado.
  - **H0018:** dashboard completo con 12 meses de historia en 0,5–0,9 s (el límite es 5 s), y aviso parcial si falla `/api/proyeccion`.
  - Celular sin scroll horizontal.
  - axe-core sin violaciones serias.
- **Accesibilidad (encontrado por axe):** los colores `--texto-3`, `--ok` y `--peligro` se oscurecieron hasta llegar al contraste AA.
- **Diálogo propio** (`components/Confirmar.tsx`, `hooks/useConfirmar.ts`): `alertdialog`, foco atrapado y Esc. Reemplaza los 3 `window.confirm` (movimientos, cuentas y reglas).
- **Renovación entre pestañas:** `navigator.locks` (`fluxus-refresh`) en `api/client.ts`; el backend no cambia.
- **Arranque de Postgres:** el healthcheck pasa a usar TCP (`pg_isready -h 127.0.0.1`). El servidor temporal de inicialización daba "sano" por el socket y la API podía conectarse mientras se apagaba.
- **CI:** job `e2e` en `ci.yml` (después de backend y frontend; sube el informe si falla).
- **Tests:** frontend 66 (6 nuevos: diálogo y renovación con dos pestañas); E2E 12, en verde dos corridas seguidas; backend 347 sin cambios.

### Sesión 2 — Fase 6: simulador what-if (CU-07 · H0014, H0015, ADR-0016)
- **Motor (`backend/app/ml/escenarios.py`, funciones puras):**
  - Aplica los movimientos simulados sobre la serie diaria de la proyección base, sin mezclarlos con el historial.
  - Calcula los cierres mensuales, el saldo mínimo con su fecha, la fecha de quiebre, el riesgo y el mensaje, y la variación contra la base.
  - `recomendar()` elige el mayor saldo mínimo; si empatan, el mayor saldo final (H0015).
- **Datos:** migración `0007` con `escenario_simulacion` (Tabla 11, con `moneda`, `fecha_ejecucion` y la foto del `resultado`) y `escenario_movimiento` (Tabla 12, con `categoria_id`).
  - Las cuotas se expanden mes a mes.
  - `es_modificacion` cambia un compromiso recurrente detectado.
- **Servicio y API (`app/services/escenarios.py`, `app/api/escenarios.py`):**
  - `POST /api/simulaciones` (CU-07), CRUD `/api/escenarios`, `ejecutar`, `archivar`, borrado lógico y `GET /api/escenarios/comparacion`.
  - A1 y A2 con los textos del TP; chequeo de propiedad; auditoría sin montos.
  - **No toca** `movimiento`, `saldo_cuenta`, `alerta` ni `notificacion` (H0014, con tests).
- **Moneda:** sin la "equivalencia en ARS" del prototipo (opción a, elegida por el usuario). Cada gasto impacta la proyección de su propia moneda.
- **UI (`frontend/src/pages/SimuladorPage.tsx`):**
  - Formulario del prototipo con cuotas, gasto o ingreso, y categoría.
  - Tarjetas de saldo actual, saldo proyectado, variación y evaluación de riesgo.
  - Gráfico `Comparativo` (base contra escenario) y tabla de impacto mensual.
  - "Cambiar un compromiso recurrente".
  - "Escenarios guardados", con comparación, insignia **Recomendado**, archivar y eliminar (con confirmación en el mismo botón).
  - Se habilitan "Simulador" en el menú, "Simular gasto futuro" en el dashboard y "Ver simulador" en las alertas.
- **Tests:**
  - Backend: 37 nuevos (motor, A1, A2, cuotas, H0014, H0015, propiedad y rendimiento < 3 s).
  - Frontend: 8 nuevos (`SimuladorPage.test.tsx`).
  - Ruff, typecheck, lint y build limpios.
- **Verificado en el navegador con el stack real:**
  - Gasto de 1,5 M: riesgo bajo.
  - Gasto de 4,5 M: riesgo alto, con fecha de quiebre.
  - Aumento del alquiler: escenario con 7 movimientos de modificación.
  - Comparación con "Notebook" recomendado.
  - Borrado con confirmación.
  - En celular, sin scroll horizontal.
  - En la base no se creó ningún movimiento real y la auditoría quedó sin montos.

### Sesión 2 — Fase 5: proyección y alertas (CU-09, CU-06 · H0009–H0013, ADR-0015)
- **Modelo (`backend/app/ml/proyeccion.py`, funciones puras):**
  - Saldo futuro = saldo actual + compromisos recurrentes (una vez por mes, en el 75 % de los meses, monto estable) + flujo variable.
  - El flujo variable usa `LinearRegression` sobre los últimos 6 meses cerrados, con los atípicos recortados por MAD. La pendiente no se extrapola: el backtest mostró que empeoraba el error.
  - Banda del 80 %, serie diaria, fecha de quiebre, déficits consecutivos y confianza.
  - Proyección parcial con menos de 3 meses (CU-09 A1).
- **Validación (H0011, D5):**
  - Backtest sintético con 60 usuarios × 12 meses (`app/ml/dataset_proyeccion.py`, `python -m app.ml.evaluar_proyeccion`).
  - **MAPE 10,3 % (≤ 15 %, cumple)**, WAPE 6,7 %, MAE $162.295 y MAPE bruto 30 % (informado). Informe en `ml/reportes/proyeccion.md`.
  - El mismo backtest corre con los datos de cada usuario (`/api/proyeccion/precision`).
- **Datos:** migración `0006` con:
  - `modelo_predictivo` (Tabla 8, con métricas que calcula el worker).
  - `proyeccion_mensual` (Tabla 10 con moneda e intervalo; absorbe la 9).
  - `alerta` (Tabla 13, con `clave` única entre las vigentes, `datos` y `fecha_resolucion`).
  - `notificacion` (Tabla 14).
  - `usuario.alertas_correo`.
- **Motor de alertas (`app/services/alertas.py`):**
  - CRITICA cuando el saldo es ≤ 0 o hay 3 o más meses de déficit.
  - ALTA cuando se proyecta un quiebre en 30 días o menos.
  - MEDIA cuando el neto proyectado es negativo.
  - BAJA para gasto alto en una categoría o un cobro recurrente duplicado.
  - Mensajes textuales del CU-06; deduplicación por clave y resolución automática.
- **Cuándo corre:**
  - En tiempo real, después de cada alta, edición o baja de movimientos, alta o archivo de cuentas e importar o deshacer.
  - Un fallo del motor nunca rompe la operación.
  - Job nocturno a las 04:00; métricas del modelo al iniciar el worker y los domingos.
- **Canales (H0013):** notificación en la app siempre; correo para ALTA y CRITICA si el usuario no lo desactivó. El resultado queda en `notificacion.data.correo`.
- **API:**
  - `GET /api/proyeccion` y `GET /api/proyeccion/precision`.
  - `GET /api/alertas`, `POST /api/alertas/{id}/leer` y `POST /api/alertas/leer-todas`.
  - `GET /api/notificaciones`, `POST /api/notificaciones/{id}/leer` y `POST /api/notificaciones/leer-todas`.
  - `PATCH /api/me` con `alertas_correo`.
- **Frontend:**
  - Dashboard según el prototipo:
    - KPIs de saldo proyectado y riesgo.
    - Gráfico real + proyectado con banda.
    - Tarjeta oscura "Alertas inteligentes".
    - Tarjetas de proyección (1, 3 y 6 meses, días al descubierto, confianza) y de recurrentes.
  - **Centro de alertas** (`/alertas`): pestañas, filtro por severidad, marcar leídas y tabla de precisión.
  - **Campana de notificaciones**, Alertas habilitado en el menú con contador y preferencia de correo en Configuración → Seguridad.
  - Un evento global (`fluxus:datos-cambiados`) recarga todo después de cada cambio.
- **Tests:**
  - Backend: 310 (39 nuevos). Cubren el modelo, el backtest con MAPE ≤ 15 %, la API y el guardado, cada regla, la deduplicación y resolución, los canales (correo, desactivado, SMTP caído), que un fallo no bloquee, la propiedad, el job nocturno, las métricas y la migración.
  - Frontend: 52 (8 nuevos).
- **Verificación en el stack real (navegador):**
  - Dashboard con la proyección del seed: riesgo BAJO; recurrentes sueldo y alquiler.
  - Un gasto de $2,5 M generó al instante la alerta CRITICA y la BAJA. Llegó el correo a mailpit (`correo: ENVIADO`), la campana mostró 2 y el riesgo pasó a ALTO.
  - Marcar leída funcionó; al borrar el gasto, las dos alertas quedaron RESUELTAS.
  - Vista móvil sin scroll horizontal.
- **Archivos nuevos:**
  - Backend:
    - `app/models/proyeccion.py`, `alembic/versions/0006_proyeccion_alertas.py`.
    - `app/ml/{proyeccion,dataset_proyeccion,evaluar_proyeccion}.py`.
    - `app/services/{proyeccion,alertas}.py`, `app/schemas/proyeccion.py`, `app/api/proyeccion.py`.
    - `tests/{historia,test_proyeccion,test_alertas}.py`.
  - Frontend: `pages/AlertasPage.tsx` (+ test), `components/alertas.tsx`, `utils/alertas.ts`.
  - Docs: `docs/adr/0015-proyeccion-y-alertas.md`, `ml/reportes/proyeccion.{md,json}`.
- **Archivos modificados:**
  - Backend:
    - API: `api/{movimientos,cuentas,importacion}.py` (reevaluación), `api/{deps,me}.py`, `main.py`.
    - Datos y esquemas: `models/{__init__,usuario}.py`, `schemas/auth.py`.
    - Servicios y soporte: `services/auth.py`, `jobs/worker.py`, `email/plantillas.py`, `core/mensajes.py`.
    - Config y tests: `pyproject.toml`, `tests/test_migrations.py`.
  - Frontend:
    - `api/client.ts`, `App.tsx`, `layout/AppLayout.tsx`.
    - `pages/{DashboardPage,ConfiguracionPage}.tsx`, `components/graficos.tsx`, `index.css`.
    - Tests: `test/utils.tsx`, `pages/App.test.tsx`.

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
1. **Push de la Fase 9**, si el usuario lo aprueba (el commit ya está hecho).
2. **Siguiente:** push a GitHub; (a) el autor crea su cuenta, cierra el registro y corre `personal.ps1 celular`; (b) demo local con datos inventados persistentes (ADR-0021). La 10B/10C, si se retoma: commit y push de la 10A; después 10B (cuenta de Oracle y VM, dominio, correo, almacenamiento S3: ver `docs/despliegue.md`) y 10C (salida a producción, con prueba de carga en el servidor).
3. **Riesgos aceptados en la Fase 9:** la ventana de gracia de 20 s debilita un poco la detección de robo; la API sigue con un solo proceso de uvicorn porque el rate limit está en memoria (consultar antes de cambiarlo).
4. **Antes de publicar (Fase 10):** el responsable revisa los textos legales (`frontend/src/legal/textos.ts`) y completa `CONTACTO_PRIVACIDAD`. La política ya menciona HTTPS y backups cifrados, que llegan con esa fase.
5. **Memoria de Docker (2 GB):** a veces ruff da «Cannot allocate memory» sobre el bind mount. Alternativa: construir `--target dev` y correr los tests ahí.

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
| U-3 | No se muestran datos inventados: lo que no estaba hecho aparecía como "Pronto". Desde la Fase 6 ya no queda ninguno |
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
| P-1 | Proyección = recurrentes + regresión lineal del flujo variable (sin extrapolar la pendiente), banda del 80 %, parcial con < 3 meses (ADR-0015) |
| P-2 | Se proyecta el saldo consolidado de la moneda **incluidas las tarjetas de crédito** (ajuste respecto del plan, que las excluía); los AJUSTE no son flujo; una moneda que solo tiene tarjeta no alerta |
| P-3 | H0011: MAPE sin saldos menores a ¼ del gasto mensual (D5) + WAPE + MAPE bruto informado; backtest sintético con test ≤ 15 % y backtest por usuario en la app |
| P-4 | Tabla 9 absorbida por la 10; Tabla 13 con `clave`, `datos` y `fecha_resolucion`; estados ACTIVA, LEIDA y RESUELTA |
| P-5 | Reglas CRITICA, ALTA, MEDIA y BAJA según el CU-06 más GASTO_ALTO y SUSCRIPCION; deduplicación por clave y resolución automática; riesgo ALTO, MEDIO o BAJO |
| P-6 | Evaluación en tiempo real después de cada cambio (nunca bloquea) + job nocturno; correo solo para ALTA y CRITICA, enviado después del commit, con preferencia del usuario |
| S-1 | Simulador: los movimientos simulados se aplican sobre la serie de la proyección base, sin reentrenar ni mezclarse con el historial (ADR-0016) |
| S-2 | Riesgo del escenario: ALTO si llega a ≤ 0 en el horizonte, MEDIO si baja del colchón (¼ del gasto mensual) o el neto queda negativo, BAJO en otro caso; la recomendación es el mayor saldo mínimo, con desempate por saldo final |
| S-3 | Tablas 11 y 12 con `moneda`, `fecha_ejecucion`, `resultado` (foto) y `categoria_id`; cuotas expandidas al guardar; `es_modificacion` para cambiar recurrentes; borrado lógico |
| S-4 | Sin "equivalencia en ARS": cada simulación usa su propia moneda, sin tipo de cambio (opción a, decisión del usuario) |
| S-5 | Cada simulación del formulario queda guardada como escenario EJECUTADO (H0014) para poder compararla (H0015); el detalle siempre recalcula con los datos del día |
| E-1 | E2E contra el build de producción en un stack Compose aislado, con Playwright en contenedor y sin puertos publicados (ADR-0017) |
| E-2 | Datos de prueba: usuario sintético por test, correos leídos de mailpit, preparación por la API del propio contexto; sin endpoints de prueba |
| E-3 | Solo en E2E: rate limit apagado y Postgres sin `fsync` (base descartable) |
| E-4 | Confirmaciones con diálogo propio accesible; renovación de sesión serializada entre pestañas con Web Locks |
| M-1 | Alcance: MVP multiusuario no comercial (ADR-0018); PLAN v1.2 con las fases 8 a 11; D9 reemplazada en parte (demo opcional por visitante) |
| M-2 | CU-15: contraseña + código por correo (`codigo_otp.proposito = BAJA`), bloqueo propio que no afecta el login, borrado físico en una transacción y auditoría anonimizada |
| M-3 | Términos y privacidad versionados (`TERMINOS_VERSION` en el backend y el frontend), exigidos en el registro y re-aceptados con un diálogo bloqueante |
| M-4 | Exportación JSON completa (`/api/me/exportar`), purga de cuentas sin activar a los 7 días y barrido de aislamiento sobre el esquema OpenAPI |

## Errores conocidos / notas
- **Docker Desktop está instalado por usuario** (`%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin`). Una terminal vieja puede no encontrar `docker`.
- **Texto del TP:** el PDF no tiene capa que el Read pueda mostrar sin poppler. Para consultarlo, se extrae a texto con `pypdf` en un contenedor `python:3.12-slim`, escribiendo en el scratchpad. Ese texto no se commitea.
- **Renovación entre pestañas:** resuelta con Web Locks (Fase 7). En navegadores sin esa API, dos pestañas que renuevan en el mismo instante todavía pueden cerrar la sesión.
- **Rate limit en memoria:** con más de una instancia de la API hay que moverlo a Redis o a Postgres.
- **Renovación cortada por una navegación (encontrado en la Fase 8):** si el usuario recarga o cambia de página justo mientras se renueva la sesión, el servidor rota la cookie pero el navegador se queda con la vieja. En la carga siguiente, la detección de reúso cierra la sesión. La prueba responsive ahora espera al layout con sesión. **Resuelto en la Fase 9** con una ventana de gracia de 20 s (ADR-0019).
- **`ruff` dentro del contenedor de la API (Fase 8; tras el reinicio de la Fase 9 volvió a funcionar sobre el montaje):** después de las corridas E2E empezó a fallar con "Cannot allocate memory" al recorrer el código montado desde E:, aunque `ls` y pytest funcionaban. Ni reiniciar el contenedor lo arregló. Lo verifiqué copiando `app`, `tests`, `alembic` y `pyproject.toml` a `/tmp` dentro del contenedor y corriendo `ruff` ahí. Si persiste, probar reiniciando Docker Desktop.
- **Versión de los términos en dos lugares** (`backend/app/core/legal.py` y `frontend/src/legal/textos.ts`): si no coinciden, aceptar los términos responde 409. Mantenerlas iguales a mano.
- **Cuentas archivadas:** no aparecen en los balances (por eso se exige saldo cero) y siguen en el histórico.
- **Histórico paginado por offset:** alcanza para un usuario. Si el volumen crece, conviene pasar a paginado por keyset.
- **Advertencia de deprecación de Starlette** sobre `httpx` en el TestClient: no afecta a los tests.
- **Riesgos abiertos del plan:** R1, R3 y R6, los tres relevantes al desplegar.
- **Alertas por moneda, sin conversión:** un usuario con ARS y USD recibe alertas separadas por moneda. Para consolidarlas haría falta un tipo de cambio.
- **Docker Desktop en el disco E: (mecánico):** se movió en la Fase 7 porque C: se llenó. Al moverlo, Docker arrancó vacío y se perdió la base de desarrollo (solo tenía datos sintéticos; se recrea con `scripts/seed-dev.ps1`). Docker tiene 2 GB de RAM (el valor por defecto de WSL2), por eso el E2E corre con 2 workers en local (`PW_WORKERS` lo ajusta).
- **Carpeta temporal `E:	mp-trace`:** quedó del análisis de trazas de la Fase 7. Se puede borrar a mano; no la crea ningún script.
- **Escenarios que envejecen:** los movimientos simulados que ya pasaron se ignoran, y la foto del listado puede quedar desactualizada hasta que se abra o se vuelva a ejecutar.
- **Simulador:** horizonte de 6 meses (el de la proyección); las cuotas que lo pasan se guardan pero no se cuentan.
- **El correo de alertas se envía dentro del pedido.** Con un SMTP lento suma hasta `SMTP_TIMEOUT` segundos, aunque solo para alertas ALTA o CRITICA nuevas. Si molesta, se pasa a una cola o al worker.
- **Docker Desktop no arranca con `ERROR_NO_SYSTEM_RESOURCES` (Fase 9):** WSL no consigue crear la VM. Pasa con mucha RAM ocupada o tras días encendida; con Inicio rápido de Windows, «Apagar» no reinicia la memoria. Solución: **Reiniciar** Windows (no Apagar). Los tests de frontend también corren en el host (`npx vitest run` en `frontend/`).
