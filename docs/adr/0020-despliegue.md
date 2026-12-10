# ADR-0020: Despliegue, backups y monitoreo

- **Estado:** aceptada
- **Fecha:** 2026-12-10
- **Contexto del plan:** Fase 10 (reúne la Fase 1)

## Contexto
La app pasa a estar online con datos financieros de terceros. Hace falta publicarla con HTTPS, poder volver atrás, no perder datos y enterarse cuando algo falla.

## Decisión
1. **Producción en Oracle** (VM ARM, Caddy). La PC de casa queda como respaldo con Cloudflare Tunnel. Se aprobó sin la comparación medida que pedía la Fase 1: los problemas de WSL y memoria de la PC ya alcanzan para descartarla.
2. **Overlays:** `compose.yml` + `compose.prod.yml` (lo común) + `compose.oracle.yml` o `compose.home.yml`. Contenedores sin capacidades, de solo lectura y con memoria acotada.
3. **IP real:** nginx solo le cree al proxy que está en la red `borde`, con subred fija. En Oracle usa `X-Forwarded-For` (Caddy descarta el del cliente); en casa, `CF-Connecting-IP`.
4. **Encabezados** en nginx, iguales en todos los entornos: CSP sin `unsafe-inline`, HSTS y demás. Las pruebas E2E fallan si una página viola la CSP.
5. **Configuración insegura = no arranca:** con `APP_ENV=oracle|home` la API exige HTTPS, cookies seguras, rate limit, STARTTLS y secretos propios.
6. **Versión = SHA del commit.** `release.yml` publica las imágenes cuando el CI pasa en `main`. `deploy.yml` se lanza a mano y entra por SSH con una clave que solo puede correr `scripts/deploy-ssh.sh`.
7. **Rollback:** si la versión nueva no responde sana, `deploy.sh` vuelve a la anterior. **La base no vuelve atrás:** toda migración tiene que ser compatible con la versión anterior de la app. `app.scripts.migrar` deja arrancar una imagen vieja sobre una base más nueva.
8. **Backups** diarios y previos a cada despliegue, cifrados con `age`. En el servidor solo está la clave pública. Cada uno se restaura en una base descartable antes de darlo por bueno. 14 días de retención y copia en un S3 externo.
9. **Bajas y backups:** `baja_reciente` guarda solo el UUID de cada cuenta eliminada, durante 30 días. Al restaurar, esas cuentas se vuelven a borrar.
10. **Monitoreo** en el worker: app, disco y backup, con aviso por correo. Un ping externo opcional detecta que se cayó el servidor entero.

## Consecuencias
- Si se pierde la clave privada de `age`, los backups no se pueden leer. Hay que guardarla en dos lugares.
- Una migración destructiva (borrar o renombrar una columna) se hace en dos despliegues.
- Quien tome control del servidor podría borrar también la copia externa: conviene que el proveedor tenga versionado o bloqueo de objetos.
- La verificación diaria prueba el volcado, no el descifrado. Con la clave privada hay que correr cada tanto `scripts/restaurar.sh ... --probar`.
