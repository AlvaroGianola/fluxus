# ADR-0017: Pruebas E2E en un entorno aislado y cierre del dashboard (Fase 7)

- **Estado:** aceptada
- **Fecha:** 2026-12-01
- **Casos de uso:** CU-08 · H0017, H0018 (y recorridos de CU-01..07, 10, 12..14, 16, 19)

## Contexto
- El plan pide E2E con Playwright para cerrar la Fase 7.
- H0018 exige que el dashboard cargue en menos de 5 s y que muestre un aviso parcial si falla un servicio.
- El TP pide un cliente web responsive.
- Quedaban dos pendientes:
  - `window.confirm` en tres lugares: no se puede estilar, bloquea la pestaña y no lo manejan bien ni las pruebas ni algunos navegadores.
  - El cierre de sesión cuando dos pestañas renuevan el token a la vez.

## Decisión
**1. Entorno aislado** (`compose.e2e.yml`, `scripts/e2e.ps1` / `scripts/e2e.sh`):
- **Qué levanta:** el proyecto Compose `fluxus-e2e`, con las **imágenes de producción** (nginx + api + worker + Postgres), más mailpit y el contenedor oficial de Playwright (versión fija, la misma de `@playwright/test`).
- **Sin puertos publicados:** no choca con el stack de desarrollo y no hace falta Node en Windows.
- **Base descartable:** es un volumen propio que se borra al terminar (`down -v`).
- **Secretos:** se generan al azar en `.env.e2e`, que está ignorado por git y se borra al terminar. `compose.yml` acepta `FLUXUS_ENV_FILE` para elegir ese archivo.
- **Cookies `Secure` sin HTTPS:** Playwright usa `network_mode: service:web`, así que el navegador entra por `http://localhost:8080`. Los navegadores tratan `localhost` como contexto seguro, y la cookie de refresh `Secure` funciona igual que en producción sin tocar la configuración de seguridad.
- **Rate limit apagado solo en este entorno** (`RATE_LIMIT_ENABLED=false`): cada prueba registra e inicia sesión con su propio usuario, y los límites ya tienen tests de backend.
- **Postgres sin `fsync`** (`synchronous_commit=off`, `full_page_writes=off`), solo en este entorno porque la base es descartable. En un disco mecánico, el `fsync` de cada commit encolaba las pruebas en paralelo hasta el timeout.
- **Workers:** 2 en local (Docker Desktop tiene 2 GB de RAM por defecto y con 3 Chromium hacía swap) y 3 en CI. `PW_WORKERS` lo ajusta.

**2. Pruebas** (`e2e/tests`, Chromium):
- **Datos:** cada prueba crea su usuario sintético `@example.com` y lee los correos (activación, OTP, recuperación y alertas) desde la API de mailpit.
- **Por la interfaz:** registro, activación, login con OTP y recuperación de contraseña.
- **Por la API dentro del mismo contexto del navegador:** la preparación de datos (sesión, cuentas e historia importada con CSV, igual que lo haría un usuario). No se abrió ningún endpoint de prueba.
- **Recorridos:** CU-12/13 con el dashboard vacío (CU-08 A1), cuentas y movimientos con categoría automática, edición y borrado con el diálogo, importación CSV y deshacer, alerta crítica (campana, correo, leída y resuelta), simulador con comparación y recomendado (H0014, H0015) y CU-16.
- **H0018:** carga del dashboard completo con 12 meses de historia en menos de 5 s (el tiempo medido queda en el informe). Además, un aviso parcial cuando se intercepta `/api/proyeccion` con un 503.
- **Celular** (Pixel 7): sin scroll horizontal en las páginas principales; el menú se abre con la hamburguesa.
- **Accesibilidad:** `@axe-core/playwright` (WCAG 2.1 A/AA), sin violaciones serias ni críticas.
- **CI:** job `e2e` en GitHub Actions después de backend y frontend. Reintenta una vez y, si falla, sube el informe HTML y las trazas.

**3. Diálogo de confirmación propio** (`components/Confirmar.tsx`, `hooks/useConfirmar.ts`):
- `role="alertdialog"`, foco inicial en "Cancelar", foco atrapado, Esc cancela y el foco vuelve al botón que lo abrió.
- Reemplaza los tres `window.confirm` (movimientos, cuentas y reglas), con el mismo texto.

**4. Renovación entre pestañas** (`api/client.ts`):
- La renovación se serializa entre pestañas con la Web Locks API (`navigator.locks`, candado `fluxus-refresh`). La segunda pestaña espera y sale con la cookie ya rotada.
- Sin la API queda la serialización por pestaña que ya existía.
- **El backend no cambia:** la detección de reúso sigue igual de estricta.

## Consecuencias
- **Primera corrida lenta:** baja la imagen de Playwright (unos 2 GB) y construye producción. Docker Desktop necesita espacio: su disco virtual quedó en E: (el C: se llenó durante la fase).
- **Tiempo de CI:** el job E2E suma varios minutos (unos 2 en local, sin contar el build) y solo corre si backend y frontend pasan.
- **Encontrado al correrlas:** el healthcheck de Postgres usaba el socket Unix y daba "sano" durante la inicialización (pasa a usar TCP), y axe marcó contrastes insuficientes en `--texto-3`, `--ok` y `--peligro` (corregidos a AA).
- **H0018 medido:** el dashboard completo con 12 meses de historia carga en 0,5–0,9 s.
- **Inestabilidad:** se esperan condiciones (elementos visibles, correo recibido) en vez de pausas fijas, y en CI cada prueba fallida se reintenta una vez.
