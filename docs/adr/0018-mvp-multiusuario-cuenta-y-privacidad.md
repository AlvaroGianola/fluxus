# ADR-0018: MVP multiusuario, baja de cuenta (CU-15) y privacidad (Fase 8)

- **Estado:** aceptada
- **Fecha:** 2026-12-02
- **Casos de uso:** CU-15 · CU-12 (aceptación de términos)
- **Reemplaza en parte:** ADR-0009 (D9, cuenta demo compartida)

## Contexto
- El 02/12/2026 el usuario cambió el alcance: Fluxus deja de ser una app para el autor con una demo, y pasa a ser un **MVP que maneja varios usuarios y sus datos**.
- La base ya era multiusuario: cada recurso tiene dueño y se chequea la propiedad en cada pedido, y las claves foráneas compuestas impiden cruzar cuentas entre usuarios.
- Con datos de terceros faltaban cosas que la Ley 25.326 exige o que un servicio abierto necesita:
  - Baja de la cuenta (CU-15).
  - Consentimiento informado.
  - Acceso a los datos propios.
  - Limpieza de cuentas basura.
  - Una prueba sistemática de que ningún endpoint expone datos de otro usuario.

## Decisión
**1. Alcance y fases** (PLAN v1.2):
- **Fase 8:** cuenta y privacidad.
- **Fase 9:** operación multiusuario (cuotas, rol de administrador, IP real detrás del proxy, prueba de carga).
- **Fase 10:** despliegue (reúne la Fase 1 y la vieja Fase 9).
- **Fase 11:** demo opcional por visitante.
- D9 queda reemplazada: no habrá una cuenta demo compartida. Si se hace la demo, cada visitante tiene un usuario efímero.

**2. CU-15, eliminar usuario** (`services/baja.py`, `POST /api/me/baja`, `/me/baja/confirmar`, `/me/baja/reenviar`):
- **Doble confirmación:**
  - Contraseña actual y después un código de 6 dígitos por correo.
  - El código se guarda con hash y vence a los 10 minutos.
  - Se reusa la tabla `codigo_otp` con una columna `proposito` (`LOGIN` o `BAJA`): cada flujo rechaza los desafíos del otro, y pedir un login no invalida una baja en curso.
- **Bloqueo propio (A2):** 5 contraseñas incorrectas bloquean la baja durante 15 minutos (`usuario.baja_intentos` y `baja_bloqueada_hasta`). No bloquea el login: si alguien con una sesión robada prueba contraseñas, no deja afuera al dueño.
- **Código (A3 y A4):**
  - A los 5 códigos incorrectos el desafío deja de servir.
  - Si el código vence, se genera y se envía otro en el mismo desafío, con un máximo de 3 reenvíos.
- **Correo (A6):** si el código no sale, la API responde con el `desafio_id` para que el usuario pida el reenvío.
- **Borrado (A5 y D8):**
  - Una sola transacción: se anonimiza la auditoría del usuario, se escribe `BAJA_USUARIO` ya anónima y se borra el usuario. Todas sus tablas caen en cascada.
  - Si algo falla, se revierte todo.
- **Auditoría anónima:** se borran `usuario_id`, `entidad_id` (cuando apunta al usuario) e `ip`. Se conservan la acción, la entidad, la fecha y el detalle (que por la lista blanca nunca tiene datos personales).
- **Después del borrado:**
  - Se borra la cookie de refresh. Las sesiones ya cayeron con el usuario y el token de acceso deja de servir porque el usuario no existe.
  - Se envía el correo de despedida con el texto del TP. Si ese correo falla, la baja no se revierte.
- **El correo queda libre** para registrarse otra vez en el momento.
- **Rol `DEMO`:** no puede eliminar la cuenta.

**3. Términos y privacidad:**
- Textos base en `frontend/src/legal/textos.ts`, en páginas públicas `/terminos` y `/privacidad`.
- La versión vigente está en `TERMINOS_VERSION`, en `backend/app/core/legal.py` y en `frontend/src/legal/textos.ts`. Las dos tienen que coincidir.
- El registro exige `acepta_terminos` y guarda la versión y la fecha.
- Las cuentas anteriores, o las que aceptaron una versión vieja, ven un diálogo bloqueante con dos opciones: aceptar (`POST /api/me/terminos`, auditado) o salir.

**4. Derecho de acceso:**
- `GET /api/me/exportar` devuelve un JSON (`fluxus-exportacion-1`) con todo lo que la base guarda del usuario: perfil, cuentas y saldos, movimientos, categorizaciones, reglas, escenarios, proyecciones, alertas y notificaciones.
- No incluye secretos ni campos de control de acceso.
- Se audita, tiene rate limit de 10 por hora y responde con `Cache-Control: no-store`.

**5. Purga:**
- El worker borra todos los días a las 03:45 las cuentas `PENDIENTE_VALIDACION` con más de 7 días, con el mismo `borrar_usuario`.
- Libera los correos tomados por registros que nunca se activaron.

**6. Barrido de aislamiento** (`tests/test_aislamiento.py`):
- Recorre todas las rutas del esquema OpenAPI que llevan un id en el path y las llama como otro usuario con los ids de recursos ajenos. Cada una tiene que responder 404 sin modificar nada.
- Una ruta nueva con un parámetro sin recurso de prueba hace fallar el test.

## Consecuencias
- Migración `0008`: columnas nuevas en `codigo_otp` y `usuario`, sin tablas nuevas.
- **Textos legales:** son un punto de partida. El responsable del sitio tiene que revisarlos y completar `CONTACTO_PRIVACIDAD` antes de publicar. La política describe HTTPS y backups cifrados, que llegan con la Fase 10.
- **Si cambia el texto legal**, hay que subir la versión en los dos lugares.
- **La baja es irreversible:** no hay período de gracia (el TP pide que la cuenta quede eliminada).
- **El rate limit sigue en memoria y por IP.** Revisarlo es parte de la Fase 9.
