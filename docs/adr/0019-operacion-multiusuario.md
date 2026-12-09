# ADR-0019: Operación multiusuario (Fase 9)

- **Estado:** aceptada
- **Fecha:** 2026-12-03
- **Historias:** H0018 · H0003 bajo carga
- **Relacionada:** ADR-0018 (MVP multiusuario), ADR-0010 (identidad y sesiones)

## Contexto
Con registro abierto (ADR-0018), un servidor chico y compartido (Oracle Always Free o la PC del autor) necesita:
- Que un usuario no pueda llenar el disco.
- Poder cerrar el registro y frenar a una cuenta abusiva sin tocar la base a mano.
- Que el rate limit y la auditoría usen la IP real del cliente y no una que el cliente invente.
- Saber cuánta gente aguanta la instancia.

Además quedaba un problema conocido de la Fase 8: si una recarga de la página cortaba la renovación del refresh, el navegador se quedaba con el token viejo, la detección de reúso lo tomaba como robo y cerraba la sesión.

## Decisión
**1. IP real.**
- El nginx del servicio web **pisa** `X-Forwarded-For` con `$remote_addr`. Antes lo agregaba al que mandaba el cliente, y uvicorn (`--forwarded-allow-ips='*'`, porque solo nginx lo alcanza) tomaba la IP inventada.
- Para la Fase 10 queda un include vacío, `/etc/nginx/real_ip/*.conf`, donde van `set_real_ip_from` y `real_ip_header` del proxy delantero (Caddy o Cloudflare Tunnel).
- `scripts/e2e.sh` comprueba en cada corrida que una IP falsa no aparezca en los logs de la API.

**2. Cuotas por usuario** (`services/cuotas.py`, variables `CUOTA_*`):

| Recurso | Límite por defecto |
|---|---|
| Cuentas | 20 |
| Movimientos | 50.000 |
| Reglas de categorización | 200 |
| Escenarios no eliminados | 50 |

- Superar una cuota responde 409 `CUOTA_EXCEDIDA`, con el recurso y el límite.
- Una importación que no entra se rechaza **entera**, nunca a medias.
- Son cuotas "blandas": se cuenta y después se inserta, así que dos pedidos simultáneos pueden pasarse por uno. Alcanza para proteger el disco.

**3. Registro abierto o cerrado** (`REGISTRO_ABIERTO`).
- Con `false`, `POST /auth/registro` responde 403 `REGISTRO_CERRADO`.
- El nuevo `GET /api/config`, público, informa `registro_abierto` y `terminos_version`. Con eso el frontend oculta «Crear cuenta» y muestra el aviso en /registro.
- Los usuarios existentes no se ven afectados.

**4. Rol `ADMIN`** (migración 0009).
- El administrador también usa las finanzas como cualquier usuario.
- **Alta solo desde el servidor:** `python -m app.scripts.crear_admin --email …` (o `scripts/crear-admin.ps1` / `.sh`) promueve a un usuario **activo** que ya se registró. No crea cuentas ni toca contraseñas, y queda auditado (`ROL_ADMIN_OTORGADO`). El administrador pasa por el mismo login con 2FA.
- **Endpoints**, todos con rate limit de 60/min:
  - `GET /api/admin/metricas`: solo agregados. Usuarios por estado, registros y usuarios activos a 7 y 30 días, usuarios cerca de una cuota (80 % o más), totales por recurso, cuotas vigentes y tamaño de la base.
  - `GET /api/admin/usuarios`: búsqueda por email o nombre, filtro por estado y paginado. Devuelve email, nombre, rol, estado, fechas y **cantidades**; nunca montos, descripciones ni cuentas.
  - `POST /api/admin/usuarios/{id}/suspender`: pasa al usuario a SUSPENDIDO, revoca **todas** sus sesiones (el access token deja de servir porque cada pedido verifica el estado) y le avisa por correo. No se puede suspender a uno mismo ni a otro administrador.
  - `POST /api/admin/usuarios/{id}/reactivar`: vuelve a ACTIVO y le avisa por correo.
- **Auditoría:** `USUARIO_SUSPENDIDO` y `USUARIO_REACTIVADO`, con el administrador como actor.
- **Frontend:** la página `/admin` y su entrada en el menú solo aparecen para `ADMIN`. A un usuario común la API le responde 403, y el barrido de aislamiento lo verifica en cada ruta de administración.

**5. Ventana de gracia del refresh** (`REFRESH_GRACIA_SEGUNDOS`, por defecto 20).
- La nueva columna `sesion_refresh.rotado_en` distingue dos casos:
  - Un token **rotado**: se vuelve a aceptar durante 20 s. Se emite otro token en la misma familia y se audita `REFRESH_GRACIA`.
  - Un token **revocado** por logout, cambio de contraseña o suspensión: no tiene gracia.
- Tampoco hay gracia si la familia ya no tiene ningún token vigente.
- Fuera de la ventana, el reúso sigue revocando toda la familia.

**6. Prueba de carga** (`compose.carga.yml`, `scripts/carga.sh` / `.ps1`, `carga/fluxus.js`).
- Corre en un stack de producción aislado, con mailpit y k6 (imagen fija).
- `app.scripts.seed_carga` siembra N usuarios **sintéticos** con 12 meses de historia, y se niega a correr si `APP_ENV` no es `carga`.
- 50 usuarios virtuales inician sesión (leen el código de 6 dígitos de mailpit) y repiten dashboard → gasto → historial → simulación.
- **Umbrales:**
  - Dashboard: p95 < 5 s.
  - Gasto: p95 < 3 s.
  - Simulación: p95 < 3 s.
  - Errores: < 1 %.
- El rate limit se apaga en ese stack porque todos los usuarios virtuales salen de la misma IP.
- No corre en CI. El reporte va en `docs/reportes/carga-fase9.md`.

## Consecuencias
- **Gracia del refresh:** durante 20 s un token robado y recién rotado se puede usar una vez más sin que salte la detección. Es un riesgo aceptado a cambio de no expulsar a usuarios legítimos.
- **Rate limit:** sigue en memoria, así que la API corre en **un solo proceso** de uvicorn. Pasar a varios procesos exige mover el rate limit a Postgres o Redis, y se consulta con el usuario antes.
- **Medición local:** la prueba de carga en la PC del autor (Docker con 2 GB sobre disco mecánico) no representa al servidor final; se repite en la Fase 10.
- **Cuenta de administrador:** es la más valiosa. Usa el mismo 2FA, está auditada y tiene rate limit, y no puede suspender a otro administrador. Quitar el rol se hace hoy desde la base, a mano y auditado por fuera.
