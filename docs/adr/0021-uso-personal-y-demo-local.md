# ADR-0021: Uso personal en la PC y demo local

- **Estado:** aceptada
- **Fecha:** 2026-12-10
- **Cambia:** el punto 1 del ADR-0020 (producción en Oracle), que queda en espera

## Contexto
El autor quiere usar Fluxus con sus datos reales desde su PC y su celular, y que otros puedan probarlo. No hace falta que esté en internet.

## Decisión
1. **Instancia privada** (`fluxus-personal`) en la PC del autor, separada del desarrollo: otro proyecto de Compose, otra base y otras claves. La maneja `scripts/personal.ps1`.
2. **Acceso:** solo publica en `127.0.0.1`. El celular entra con **Tailscale** (`tailscale serve`, con HTTPS), nunca con `funnel`, que la expondría a internet.
3. **Correo:** un buzón local (mailpit), al que solo llega quien está en la PC o en la red de Tailscale.
4. **Volúmenes externos** a Compose: ningún `down -v` puede borrar los datos.
5. **Demo:** cada persona baja el repo y la corre en su propia PC, con datos inventados que no se borran solos. Reemplaza a la demo por visitante de la Fase 11.

## Consecuencias
- El celular funciona solo con la PC encendida, sin suspender y con Docker abierto.
- El código de 6 dígitos protege menos: el buzón está en la misma red que la app. La primera barrera son la cuenta de Tailscale (con verificación en dos pasos) y el bloqueo de los dispositivos.
- El autor tiene que sacar de la PC la clave de los backups y una copia de ellos.
- Los avisos del monitoreo llegan al buzón local.
