# Backend de Kaizu (FastAPI)

Ver [la guía de puesta en marcha](../README.md) en la raíz del repo.

- `app/core/` — configuración, logging, seguridad y constantes de balance del juego.
- `app/db/` — motor, sesiones y registro de modelos para Alembic.
- `app/models/` — tablas (SQLModel).
- `app/schemas/` — contratos de entrada/salida de la API (Pydantic).
- `app/routers/` — endpoints HTTP.
- `app/services/` — lógica de negocio (HP, XP, racha) — se llena en Fase 2.
- `app/storage/` — evidencia en S3/R2, URLs firmadas.
- `app/analytics/` — eventos de producto.
- `app/worker/` — scheduler y jobs (cierre de día).
