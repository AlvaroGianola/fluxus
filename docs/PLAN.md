# Plan de acción — Fluxus autohosteado (Opción 2 Oracle + Opción 3 casa)

_Versión 1.2 · 02/12/2026 · Estado: **aprobado** (D1–D9 confirmadas; ver `docs/adr/`). **1.2: el alcance pasa a un MVP multiusuario (ADR-0018)**; fases 8 a 11 replanificadas._

## 1. Estado de partida
- Sin código. La única base es la especificación del TP (Entrega Final v2.1): 15 casos de uso, 21 historias, 15 tablas, prototipos y la arquitectura de seguridad.
- Equipo del autor: Windows x64.
- Hosting: se descarta AWS. Se evalúan Oracle Cloud Always Free (ARM, 2 OCPU / 12 GB) y el autohosteo en casa con Cloudflare Tunnel.

## 2. Cambios respecto del documento del TP
| Del TP | Pasa a ser | Por qué |
|---|---|---|
| Lambda + API Gateway | Contenedor con FastAPI | Portable entre Oracle y casa |
| RDS PostgreSQL | Postgres 16 en contenedor con volumen persistente | Gratis y portable |
| SageMaker | Modelo de scikit-learn (`.joblib`) dentro de la API | Sin costo, menos piezas |
| EventBridge + SNS | Scheduler (APScheduler) en el contenedor `worker` + correo SMTP | Ídem |
| CloudFront + WAF + Route 53 | Oracle: Caddy (HTTPS automático) · Casa: Cloudflare Tunnel | Gratis, sin abrir puertos en casa |
| KMS + Secrets Manager | `.env` fuera del repo + cifrado de disco + backups cifrados | Proporcional a una app de uso personal |
| CloudTrail / GuardDuty | Tabla `auditoria` + logs estructurados | Ídem |
| Tablas Transacción + Movimiento | Una sola tabla `movimiento` (D4) | Hoy duplican casi los mismos datos |
| MAPE ≤ 15% | MAE en pesos como métrica principal; el MAPE se informa aparte (D5) | El MAPE se dispara con saldos cercanos a 0 |
| Notificaciones push | Correo + alertas dentro de la app (D6) | No hay app nativa |
| Sin recuperación ni cambio de contraseña | CU-16 Recuperar contraseña, CU-17 Cambiar contraseña, CU-18 Actualizar perfil y reenvío del código (CU-13) | El prototipo de login incluye "Olvidé mi contraseña" (ADR-0012) |

Los casos de uso, las reglas de negocio y los criterios de aceptación se mantienen.

## 3. Combinación de las opciones
- **Casa (Opción 3):** desarrollo y staging; acceso desde el celular vía Cloudflare Tunnel.
- **Oracle (Opción 2):** "producción" y demo del portfolio, siempre encendido.
- **Si Oracle no tiene capacidad ARM:** casa pasa a ser la productiva. La decisión final sale de la Fase 1.

```
compose.yml (base): db (Postgres) · api (FastAPI) · worker · web (React estático)
compose.dev.yml    → + mailpit (correo de prueba), hot reload
compose.home.yml   → + cloudflared (túnel), sin puertos abiertos
compose.oracle.yml → + caddy (HTTPS, puertos 80/443) + backup diario
```

## 4. Estructura del repo
```
fluxus/
├── CLAUDE.md, ESTADO_PROYECTO.md, README.md
├── docs/ (PLAN.md, adr/, especificacion/<PDF del TP>)
├── .env.example, .gitignore, .gitattributes
├── compose.yml, compose.dev.yml, compose.home.yml, compose.oracle.yml
├── scripts/ (dev.ps1, test.ps1, seed-demo.ps1, deploy.sh, backup.sh, restore.sh)
├── infra/ (caddy/Caddyfile, cloudflared/config.yml, oracle/setup-vm.sh)
├── backend/
│   ├── pyproject.toml, Dockerfile, alembic/
│   ├── app/ (main, config, db, models/, schemas/, api/, services/,
│   │        security/, ml/, jobs/, email/)
│   └── tests/
├── ml/ (data/, train_*.py, evaluate_*.py, models/)
├── frontend/ (Vite + React + TS: pages/, components/, api/, hooks/, tests/)
└── .github/workflows/ (ci.yml, release.yml)
```
Modelos de datos en `backend/app/models/`: usuario, cuenta, movimiento, categoria, regla_categorizacion, categorizacion_automatica, modelo_predictivo, proyeccion_mensual, escenario (+ movimientos del escenario), alerta, notificacion, auditoria.

## 5. Fases
Cada fase cierra con algo que funciona, tests en verde y `ESTADO_PROYECTO.md` actualizado.

| Fase | Contenido | Casos de uso / historias | Criterio de cierre |
|---|---|---|---|
| 0 | Esqueleto: repo, compose base y dev, API `/health`, frontend en blanco, migración inicial, ADRs | — | `scripts/dev.ps1` levanta todo |
| 1 ⏸ | **Diferida (30/11/2026, decisión del usuario); desde la v1.2 forma parte de la Fase 10.** Se desarrolla en local primero; el despliegue lo encara el usuario más adelante. Prueba de despliegue en casa (túnel) y en Oracle (Caddy); imágenes multi-arquitectura; medición de latencia, RAM y mantenimiento | H0019 (parcial) | Tabla comparativa + decisión de cuál es el productivo |
| 2 | Identidad: registro con validación por correo (24 h), login con OTP (10 min), bloqueo tras 5 intentos (15 min), JWT + refresh, rate limiting, RBAC, auditoría | CU-12, CU-13 · H0001, H0002 | Tests de todos los cursos alternativos |
| 3 | Cuentas, movimientos, balances atómicos por cuenta y moneda, histórico con filtros, edición auditada, chequeo de propiedad | CU-01–04, 10, 11, 14 · H0003–H0005 | Registro en < 3 s; sin cambios parciales |
| 4 ✅ | **Hecha (ADR-0014):** reglas → historial → modelo → Otros; 98,8 % en comercios no vistos. NLP: dataset sintético, entrenamiento versionado, reglas con prioridad, respaldo "Otros", reclasificación, import del CSV etiquetado a mano | CU-05 · H0006–H0008 | Precisión ≥ 85% sobre datos reales |
| 5 ✅ | **Hecha (ADR-0015):** MAPE 10,3 % en el backtest sintético. Proyección (1/3/6 meses, recurrentes, aviso de poco historial), job nocturno, motor de alertas con severidad, correo + app | CU-09, CU-06 · H0009–H0013 | Reporte de MAE y MAPE |
| 6 ✅ | **Hecha (ADR-0016):** sin equivalencia en ARS (decisión del usuario). Simulador what-if sin tocar datos reales + recomendación del escenario con mayor saldo mínimo | CU-07 · H0014, H0015 | Respuesta en < 3 s |
| 7 ✅ | **Hecha (ADR-0017):** E2E con Playwright en un stack aislado, diálogo de confirmación propio, H0018 medido (< 1 s). **UI base adelantada (ADR-0012):** sistema de diseño, layout, login, dashboard, movimientos y configuración ya hechos; las tarjetas prospectivas y el centro de alertas se hicieron en la Fase 5, y el simulador en la 6. Frontend completo según los prototipos + dashboard con aviso parcial si falla un servicio; E2E con Playwright | CU-08 · H0016–H0018 | Carga en < 5 s |
| 8 ✅ | **Hecha (ADR-0018): cuenta y privacidad.** CU-15 (contraseña + código; borrado físico y auditoría anonimizada), términos y privacidad con aceptación versionada, exportación completa de los datos, purga de cuentas sin activar a los 7 días, barrido automático de aislamiento entre usuarios | CU-15 | Tests en verde |
| 9 ✅ | **Hecha (ADR-0019): operación multiusuario.** Registro abierto o cerrado (`REGISTRO_ABIERTO`), ventana de gracia de 20 s para el refresh rotado, reporte en `docs/reportes/carga-fase9.md` (50 usuarios: p95 del dashboard 565 ms, 0 % de errores). Cuotas por usuario, rol `ADMIN` con métricas agregadas (sin datos financieros) y suspender/reactivar, IP real solo desde el proxy de confianza, prueba de carga con usuarios concurrentes | H0018, H0003 bajo carga | Tests + reporte de carga |
| 10 (10A ✅) | **10A hecha (ADR-0020): todo lo que no necesita cuentas. Faltan 10B (cuentas del usuario) y 10C (salida a producción).** **Despliegue** (reúne la Fase 1 y la vieja Fase 9): elegir Oracle o casa, CI/CD por SSH con rollback, SMTP real con SPF/DKIM, backup cifrado fuera del servidor + restauración probada, monitoreo, checklist OWASP + ZAP | H0019–H0021 | App online |
| 11 | **Cambió (ADR-0021): instancia privada del autor (hecha) + demo que cada persona corre en su PC con datos inventados persistentes (pendiente). 10B y 10C quedan en espera.** Antes: **Demo del portfolio (opcional):** demo por visitante, usuario efímero con datos sintéticos que se borra a las 24 h (reemplaza la cuenta demo compartida de D9) | — | Demo funcionando |

## 6. Riesgos
| # | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R1 | Sin capacidad ARM en Oracle, o rechazan el alta | Media | Medio | Se prueba en la Fase 1; alternativas: VM AMD micro o casa como productiva |
| R2 | Oracle apaga instancias gratuitas que considera ociosas | Baja–media | Alto | Actividad del worker, backups diarios fuera del servidor, restauración probada |
| R3 | La PC de casa se apaga o se reinicia (Windows Update, cortes) | Alta | Medio | Usarla para staging; inicio automático de Docker; `restart: unless-stopped` |
| R4 | Incompatibilidades amd64/arm64 | Media | Medio | Build multi-arquitectura desde la Fase 1 |
| R5 | WSL2 en Windows: rendimiento de archivos y finales de línea | Media | Bajo | `.gitattributes` con LF; validar en la Fase 0 |
| R6 | Correos en spam o rechazados | Media | Medio | Dominio propio con SPF/DKIM y proveedor transaccional |
| R7 | Pocos datos reales para la NLP y la proyección | Alta | Medio | Sintéticos + varios meses de movimientos propios; métricas honestas |
| R8 | Fuga de datos financieros (propios o de terceros) | Baja | Alto | Postgres nunca expuesto, cifrado de disco, secretos fuera del repo, barrido de aislamiento entre usuarios (Fase 8), revisión OWASP en la Fase 10 |
| R9 | Que el plan crezca más allá del MVP | Media | Medio | Cambios de alcance registrados y aprobados antes de hacerlos |
| R10 | Abuso del registro abierto (bots, cuentas basura) | Media | Medio | Rate limit, activación por correo, purga de cuentas sin activar, cuotas y suspensión (Fase 9), opción de cerrar el registro |
| R11 | La VM gratuita se queda sin disco o memoria con muchos usuarios | Media | Alto | Cuotas por usuario, prueba de carga y monitoreo (Fases 9 y 10) |
| R12 | Responsabilidad legal por datos de terceros (Ley 25.326) | Media | Alto | Términos y privacidad aceptados y versionados, baja y exportación de datos (Fase 8); revisión del texto por el responsable antes de publicar |

## 7. Prerequisitos del usuario
1. Aprobar este plan y las decisiones D1–D9 (`ESTADO_PROYECTO.md`).
2. Tener Docker Desktop (WSL2), Git y una cuenta de GitHub.
3. Para la Fase 1: cuenta de Oracle Cloud (el alta la hace el usuario), dominio (para el túnel y el correo) y proveedor de correo.
