# ADR-0010: Modelo de identidad y sesión (Fase 2)

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Casos de uso:** CU-12, CU-13 · H0001, H0002

## Contexto
El TP define los flujos de registro y login con segundo factor, pero el diccionario de datos no alcanza para implementarlos:
- La Tabla 1 (Usuario) no tiene el estado "pendiente de validación" que usa el CU-12.
- La Tabla 1 tampoco tiene dónde guardar hasta cuándo dura el bloqueo temporal ni el rol que exige el RBAC.
- No hay tablas para el enlace de activación, el código OTP ni la sesión.

## Decisión
1. **Usuario (Tabla 1) con agregados:**
   - El estado `PENDIENTE_VALIDACION` se suma a ACTIVO, INACTIVO, SUSPENDIDO y ELIMINADO, y se valida con un CHECK.
   - `bloqueado_hasta` (timestamptz): bloqueo de 15 minutos tras 5 intentos fallidos.
   - `rol` (USUARIO | DEMO), validado con un CHECK. ADMIN se agrega solo si hace falta.
   - El email se guarda en minúsculas (CHECK) y es único.
2. **Tablas auxiliares,** que guardan solo hashes y nunca el valor:
   - `token_verificacion`: el enlace de activación. Vence a las 24 horas y es de un solo uso; reenviar invalida los anteriores.
   - `codigo_otp`: su `id` es el `desafio_id` que ve el cliente. Guarda un HMAC-SHA256 del código con una clave del servidor (`OTP_SECRET`) y vence a los 10 minutos. Si el código vence (A3), se regenera en la misma fila.
   - `sesion_refresh`: el refresh token rotativo, agrupado por `familia`. Reusar un token ya rotado revoca toda la familia.
3. **Auditoría (Tabla 15):** `usuario_id` pasa a NULL cuando se borra el usuario (`ON DELETE SET NULL`), para preparar la baja de D8. `detalle` pasa por una lista blanca de claves.
4. **Contador único de intentos:** los fallos de contraseña y de OTP suman al mismo `intentos_fallidos`, como describe la Tabla 1 ("intentos fallidos MFA/login"). Al llegar a 5 se bloquea por 15 minutos, y el contador se reinicia con un login completo o cuando vence el bloqueo.
5. **Sesión:**
   - El access token es un JWT HS256 de 15 minutos; el frontend lo guarda solo en memoria.
   - El refresh token es opaco y dura 7 días. Va en una cookie `httpOnly`, `Secure` y `SameSite=Strict`, restringida a `/api/auth`.
   - Refresh y logout exigen la cabecera `X-Requested-With: fluxus` como defensa CSRF adicional.
   - El RBAC toma el rol de la base, no el que viene en el token.
6. **Mensajes:** se usan los textuales del TP, incluido el A2 del CU-12, que revela que un correo ya está registrado. Se mitiga con rate limiting: 5 registros por hora por IP. El login, en cambio, no revela nada:
   - Con un usuario inexistente responde lo mismo que con una contraseña incorrecta y verifica contra un hash de relleno para igualar el tiempo.
   - El estado "pendiente" solo se informa si la contraseña es correcta.
7. **Rate limiting** con slowapi, en la memoria del proceso: hay una sola instancia de la API. Si se escala a varias, hay que llevarlo a Redis o a Postgres.

## Consecuencias
- El modelo se aparta de la Tabla 1 en tres columnas y suma tres tablas; todo queda documentado acá.
- Dos pestañas que renuevan la sesión exactamente a la vez pueden disparar la detección de reúso y cerrar la sesión. Dentro de una misma pestaña, el frontend lo evita encolando los refresh.
- `test_modelos_coinciden_con_migraciones` impide que los modelos y las migraciones se desincronicen.
