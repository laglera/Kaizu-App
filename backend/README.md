# Backend de Kaizu (FastAPI)

Ver [la guía de puesta en marcha](../README.md) en la raíz del repo.

- `app/core/` — configuración, logging, seguridad y constantes de balance del juego.
- `app/db/` — motor, sesiones, tipos de columna compartidos y catálogo inicial (`seed.py`).
- `app/models/` — tablas (SQLModel).
- `app/schemas/` — contratos de entrada/salida de la API (Pydantic).
- `app/routers/` — endpoints HTTP.
- `app/services/` — lógica de negocio: identidad, perfil y hábitos (HP, XP y racha en Fase 2).
- `app/api/` — dependencias de FastAPI (usuario autenticado, verificado, no bloqueado).
- `app/storage/` — evidencia en S3/R2, URLs firmadas.
- `app/analytics/` — eventos de producto.
- `app/worker/` — scheduler y jobs (cierre de día).
