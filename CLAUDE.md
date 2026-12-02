# CLAUDE.md — Instrucciones del proyecto Fluxus

Claude Code lee este archivo automáticamente al abrir el repo. Antes de hacer cualquier cosa:
1. Leé `ESTADO_PROYECTO.md` (en qué quedamos y qué sigue).
2. Leé `docs/PLAN.md` (el plan aprobado: arquitectura, fases, riesgos).
3. Si hace falta el detalle funcional, consultá `docs/especificacion/` (el PDF del TP: casos de uso CU-01 a CU-15, historias H0001 a H0021 y el diccionario de datos con las tablas 1 a 15).

## Qué es Fluxus
Una app web de finanzas personales: carga de movimientos, categorización automática de gastos (NLP), proyección del saldo de cierre de mes, alertas de quiebre de caja y un simulador what-if que recomienda el escenario con mayor saldo mínimo proyectado. Desde el 02/12/2026 es un **MVP multiusuario** (ADR-0018): cualquier persona puede registrarse y la app tiene que aislar y proteger los datos de cada usuario. No es comercial y también va al portfolio del autor. Se autohostea: Oracle Cloud Always Free y/o la PC del autor (Windows + Docker Desktop/WSL2).

## Reglas de trabajo (obligatorias)
1. **Planificar antes de codear.** Para cada fase o cambio no trivial: analizar el estado, proponer un plan (archivos a crear o modificar, riesgos) y **detenerse a esperar la aprobación** del usuario.
2. **Handoff al cerrar.** Al terminar cada sesión, o al acercarse al límite de contexto, actualizar `ESTADO_PROYECTO.md` con:
   - Tareas completadas.
   - Archivos creados o modificados.
   - Qué queda pendiente exactamente para el próximo paso.
   - Decisiones técnicas tomadas y errores conocidos.
3. No cambiar el alcance ni las decisiones D1–D9 sin que el usuario lo apruebe; si cambian, registrarlo en `ESTADO_PROYECTO.md` y en `docs/adr/`.
4. Respetar los casos de uso del TP (mensajes, cursos alternativos, reglas), salvo los cambios que figuran en la sección 2 de `docs/PLAN.md`.
5. Cada fase cierra con tests en verde.
6. Responder en castellano.

## Stack y convenciones
- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, pytest.
- ML: scikit-learn (TF-IDF + regresión logística para categorizar; regresión para proyectar), modelos `.joblib` en `ml/models/`.
- Frontend: React + Vite + TypeScript.
- Base de datos: PostgreSQL 16. Nunca exponerla a internet.
- Orquestación: `compose.yml` como base, más los overlays `compose.dev.yml`, `compose.home.yml` (Cloudflare Tunnel) y `compose.oracle.yml` (Caddy).
- Imágenes multi-arquitectura (amd64 + arm64), porque Oracle es ARM.
- Scripts: PowerShell para Windows (`scripts/*.ps1`) y bash para el servidor (`scripts/*.sh`).
- Finales de línea LF (`.gitattributes`).
- Secretos solo en `.env`, que no se commitea; mantener `.env.example` al día.
- Datos financieros reales (del autor o de cualquier usuario): nunca en el repo, en logs ni en fixtures. Para pruebas y para el demo, usar datos sintéticos.

## Seguridad mínima no negociable
Contraseñas con hash salado (argon2 o bcrypt) · OTP hasheado, de 6 dígitos, con vencimiento a los 10 minutos · bloqueo de 15 minutos tras 5 intentos fallidos · JWT de corta duración + refresh en cookie httpOnly · rate limiting · chequeo de propiedad en cada recurso · auditoría sin datos sensibles · no se almacenan datos de tarjeta (RF-03).
