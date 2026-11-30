# ADR-0002: Compose base más overlays por entorno

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Decisión del plan:** D2

## Contexto
Hay dos hostings posibles (casa con Cloudflare Tunnel y Oracle con Caddy) más el entorno de desarrollo.

## Decisión
`compose.yml` define los servicios comunes (db, api, worker, web). Los overlays `compose.dev.yml`, `compose.home.yml` y `compose.oracle.yml` agregan lo propio de cada entorno. El servicio `web` (nginx) es la única puerta de entrada y hace de proxy de `/api` hacia la API.

## Consecuencias
Cambiar de hosting no toca código. Hay que validar cada combinación con `docker compose config`.
