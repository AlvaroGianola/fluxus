# Revisión de seguridad — Fase 10 (10/12/2026)

## Escaneo con OWASP ZAP
`scripts/zap.sh`, contra el build de producción en un stack local descartable.

| Escaneo | Reglas que pasan | Altas | Avisos |
|---|---|---|---|
| Web, sin sesión (rastreo y ataque) | 141 | 0 | 2 |
| API, con sesión de administrador (ataque desde el OpenAPI) | 119 | 0 | 1 |

**Avisos aceptados:** *HTTP Only Site*, porque el stack de pruebas no usa HTTPS (en producción lo pone Caddy); y *Cross-Origin-Embedder-Policy*, que solo hace falta para APIs que la app no usa.

**Hallazgos corregidos:**
- Un carácter nulo en un texto daba error 500. Ahora da 422 en toda la API (`core/errors.py`).
- Al investigarlo: los errores de SQL escribían los valores en el log (podían incluir datos de usuarios). Ahora se ocultan (`hide_parameters`, `db.py`).

**Límites:** ZAP no completa los identificadores de las rutas (`/cuentas/{id}`), así que ahí casi no ataca: lo cubren los tests de aislamiento. Se excluyeron la baja y la suspensión de cuentas, y el rate limit estuvo apagado. No reemplaza una prueba de intrusión hecha por una persona.

## OWASP Top 10 (2021)
| Riesgo | Cómo se cubre | Estado |
|---|---|---|
| A01 Control de acceso | Propiedad verificada en cada recurso, RBAC, barrido automático de aislamiento (`test_aislamiento.py`) | ✅ |
| A02 Fallas criptográficas | argon2, OTP y tokens hasheados, HTTPS y HSTS, TLS verificado hacia el SMTP (antes no se verificaba), backups cifrados | ✅ Falta ver el certificado real (10C) |
| A03 Inyección | SQLAlchemy con parámetros, Pydantic, React, CSP sin `unsafe-inline` | ✅ |
| A04 Diseño inseguro | Bloqueo de 15 min, rate limit, cuotas, doble confirmación en la baja | ✅ |
| A05 Mala configuración | No arranca si la configuración es insegura; contenedores sin capacidades y de solo lectura; sin `/docs`; base sin puertos | ✅ |
| A06 Componentes vulnerables | Dependencias y acciones con versión fija | ⚠️ Sin revisión automática (Dependabot) |
| A07 Autenticación | OTP, JWT de 15 min, refresh rotativo con detección de reúso | ✅ |
| A08 Integridad | Solo se despliegan commits de `main` con CI en verde; la clave de CI solo puede desplegar | ⚠️ Imágenes y acciones por etiqueta, no por hash |
| A09 Registro y monitoreo | Auditoría, logs sin datos personales, monitoreo con aviso | ✅ |
| A10 SSRF | La app no pide URLs que elija el usuario | ✅ |
