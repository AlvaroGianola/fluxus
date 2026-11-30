# ADR-0001: Stack tecnológico

- **Estado:** aceptada
- **Fecha:** 2026-11-30
- **Decisión del plan:** D1

## Contexto
El TP proponía una arquitectura serverless en AWS (Lambda, RDS, SageMaker). El proyecto pasa a ser autohosteado, gratis y mantenido por una sola persona.

## Decisión
Backend en Python 3.12 con FastAPI, SQLAlchemy 2, Alembic y Pydantic v2; frontend en React + Vite + TypeScript; PostgreSQL 16; todo orquestado con Docker Compose. Dependencias de Python con uv (lockfile reproducible).

## Consecuencias
Un solo lenguaje para la API y el ML (scikit-learn). El mismo setup corre en Oracle y en la PC de casa. Se pierde la escala automática de serverless, que no hace falta para un solo usuario.
