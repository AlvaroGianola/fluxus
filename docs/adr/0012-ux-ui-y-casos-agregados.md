# ADR-0012: UI según los prototipos del TP y casos de uso agregados

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Origen:** pedido del usuario ("la UX/UI no respeta los lineamientos del PDF"; "agregá Olvidé mi contraseña y todo caso de uso que creas pertinente; revisá las decisiones")

## Contexto
La UI de las Fases 2 y 3 era funcional pero provisoria; el plan dejaba el diseño para la Fase 7. El PDF trae prototipos (pp. 99–106: Login, Dashboard 1 y 2, Simulador, Alertas y Movimientos) con un lenguaje visual claro, y el login del prototipo incluye "Olvidé mi contraseña", que no tiene caso de uso en el TP.

## Decisión
### 1. Se adelanta a ahora la parte visual de la Fase 7
- **Sistema de diseño** con los tokens de los prototipos: fondo lavanda, tarjetas blancas de 20 px de radio, botón principal azul marino, acento índigo→violeta, tarjetas destacadas oscuras, chips de categoría y montos con flecha. Fuente Inter servida desde la app (`@fontsource-variable/inter`, sin Google Fonts) e íconos `lucide-react`.
- **Estructura:** barra lateral (Dashboard, Movimientos, Simulador, Alertas, Configuración) y barra superior (buscador, selector de moneda ARS/USD/EUR, menú del usuario). Responsive: menú hamburguesa en pantallas angostas.
- **Pantallas:**
  - Login en dos columnas: tarjeta más vista previa decorativa.
  - Dashboard:
    - Indicadores reales: saldo, ingresos, gastos y neto del mes.
    - Gráfico de evolución del saldo de 30 días.
    - Torta de categorías y tarjeta oscura con el saldo por cuenta.
    - Movimientos recientes.
    - Cada bloque avisa por separado si falla (CU-08).
  - Movimientos: indicadores del filtro, filtros avanzados con chips, tabla, exportar CSV y alta/edición en panel lateral.
  - Configuración: Perfil, Seguridad y Cuentas.
- **Sin datos inventados:**
  - Simulador y Alertas aparecen deshabilitados con la etiqueta "Pronto".
  - Las tarjetas de riesgo, inflación y proyección del prototipo se suman cuando existan esos datos (Fases 5 y 6).
  - La vista previa del login es decorativa y lo dice ("Vista previa").
- **Solo tema claro**, como los prototipos; se quita el modo oscuro automático.
- **Gráficos en SVG propio**, sin librería: la app queda liviana, unos 74 KB de JS comprimido.
- **Se integran pantallas:** Cuentas pasa a Configuración y Balances al Dashboard. Las rutas viejas redirigen.

### 2. Backend de apoyo
- **`GET /api/resumen?moneda=`:** saldo, mes en curso, gastos por categoría, evolución reconstruida desde el saldo actual y movimientos recientes.
- **Histórico (CU-11) ampliado:**
  - Filtros nuevos `q` (texto en la descripción o la categoría, con los comodines escapados) y `moneda`.
  - `totales` por moneda calculados sobre todo el filtro, no solo la página.
- **`GET /api/movimientos/exportar`:** CSV con `;` como separador, coma decimal y BOM, pensado para Excel en es-AR, y protegido contra inyección de fórmulas.

### 3. Casos de uso agregados (numeración que continúa la del TP)
| CU | Nombre | Reglas principales |
|---|---|---|
| CU-16 | Recuperar contraseña | Respuesta siempre igual (no revela si el correo existe). Enlace de 30 min, de un solo uso; uno nuevo anula al anterior. Con la contraseña nueva se cierran todas las sesiones y se levanta el bloqueo. Si la cuenta estaba pendiente, queda activa (abrir el enlace prueba que el correo es suyo). |
| CU-17 | Cambiar contraseña | Exige la actual y que la nueva sea distinta y cumpla la política. Cierra las demás sesiones y conserva la actual (por eso vive en `/api/auth/password`, donde llega la cookie de refresh). |
| CU-18 | Actualizar perfil | Edita el nombre; el correo no se puede cambiar. |
| CU-13 (ampliado) | Reenviar código | Un código nuevo para el mismo desafío, hasta 3 veces; después, a reingresar las credenciales. |

- `token_verificacion` pasa a tener un `proposito` (ACTIVACION o RECUPERACION), con la migración `0004`. Un enlace de un propósito no sirve para el otro.
- Rate limits nuevos: recuperar 5/h, reenviar código 5/min y cambiar contraseña 5/min por IP.

### 4. Revisión de las decisiones D1–D9
Se revisaron todas y **se mantienen**:
- **D1** (stack), **D2** (overlays) y **D3** (multi-arquitectura) siguen siendo correctas para el autohosteo.
- **D4** ya está implementada (ADR-0011).
- **D5**, **D6** y **D7** aplican a fases futuras sin novedades.
- **D8** encaja con la nueva FK `ON DELETE SET NULL` de auditoría.
- **D9** (demo): el menú del usuario ya distingue "Cuenta demo".

Los cambios de esta sesión son agregados y no contradicen ninguna D.

Sí se ajustan dos decisiones operativas anteriores:
- **El plan de fases:** la Fase 7 se reduce a lo que depende de las Fases 5 y 6 (tarjetas prospectivas, centro de alertas, simulador) más las pruebas E2E con Playwright.
- **El modo oscuro automático** de la UI provisoria se reemplaza por el tema claro único de los prototipos.

## Consecuencias
- Hay tres casos de uso más que mantener (CU-16, CU-17, CU-18), con sus tests (backend: `test_cuenta_usuario.py`).
- La UI depende ahora de `lucide-react` y `@fontsource-variable/inter`.
- Los tests de frontend se reescribieron para la nueva estructura (`App.test.tsx`, `LoginPage.test.tsx`).
