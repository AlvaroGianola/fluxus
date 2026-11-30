# ADR-0003: Imágenes multi-arquitectura en GHCR

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Decisión del plan:** D3

## Contexto
Oracle Always Free usa ARM (Ampere) y la PC de casa es x86-64.

## Decisión
Las imágenes se construyen para linux/amd64 y linux/arm64 con buildx y se publican en GitHub Container Registry. Solo se usan imágenes base que tengan las dos arquitecturas.

## Consecuencias
El build tarda más (emulación QEMU para arm64 en CI). Se evita compilar en el servidor.
