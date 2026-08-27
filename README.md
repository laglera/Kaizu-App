# Kaizu

App de hábitos gamificada: evidencia real por cada hábito, progresión con riesgo (XP, niveles, HP,
racha) y comunidad como motor de compromiso. Sin dinero ni apuestas de por medio.

- [PROJECT.md](PROJECT.md) — visión, alcance y fases.
- [DECISIONS.md](DECISIONS.md) — balance del juego y correcciones de producto.
- [ARCHITECTURE.md](ARCHITECTURE.md) — decisiones técnicas y su porqué.

**Estado**: Fase 1 cerrada — registro y sesión, perfil y hábitos personalizables funcionando de
punta a punta.

---

## Requisitos

| Herramienta | Versión | Para qué |
|---|---|---|
| [Docker](https://docs.docker.com/get-docker/) | 24+ | Postgres y almacenamiento local |
| [uv](https://docs.astral.sh/uv/) | 0.5+ | Entorno de Python del backend |
| Node.js | 22+ | Frontend |
| Python | 3.12 | Lo instala `uv` si no lo tienes |

## Puesta en marcha

```bash
git clone <este-repo> && cd Kaizu-App

make setup     # .env, entorno de Python y node_modules
make up        # Postgres + almacenamiento local (MinIO)
make migrate   # crea el esquema
make seed      # siembra el catálogo de hábitos predefinidos
```

Después, en tres terminales:

```bash
make api       # http://localhost:8000  (docs en /docs)
make web       # http://localhost:3000
make worker    # tareas programadas
```

En http://localhost:3000 puedes crear una cuenta, elegir hábitos del catálogo o crear los tuyos, y
verlos en tu panel.

**El correo no sale a ningún sitio en local**: con `EMAIL_BACKEND=console`, los mensajes de
confirmación y de recuperación de contraseña se imprimen en la terminal de `make api`. Copia el
enlace de ahí.

> Si ya tienes un Postgres escuchando en el 5432, cambia `POSTGRES_PORT` en tu `.env` (p. ej. 5433).

### Todo en Docker

```bash
make stack     # db + almacenamiento + api + worker; migra al arrancar
```

El frontend se sigue arrancando aparte con `make web`.

## Comandos

`make help` los lista todos. Los de uso diario:

| Comando | Qué hace |
|---|---|
| `make check` | Todo lo que exige CI: lint, tipos y tests |
| `make test` / `make cov` | Tests del backend, con o sin cobertura |
| `make format` | Formatea backend (Ruff) y frontend (Prettier) |
| `make migration m="mensaje"` | Autogenera una migración |
| `make reset-db` | Borra la base de datos, la recrea y la siembra |
| `make seed` | Siembra el catálogo de hábitos (idempotente) |
| `make backup` / `make restore-test` | Volcado y prueba de restauración |

## Variables de entorno

`.env` en la raíz (lo consume el backend) y `frontend/.env.local` (solo `NEXT_PUBLIC_*`). Ambos se
crean desde sus `.example` con `make setup` y **no se versionan**.

Para producción, como mínimo: `JWT_SECRET_KEY` generada de verdad
(`python -c "import secrets; print(secrets.token_urlsafe(48))"`), `DATABASE_URL` del proveedor,
credenciales del bucket **en región UE** y `ENV=production`.

## Estructura

```
backend/    FastAPI · SQLModel · Alembic · worker (APScheduler)
frontend/   Next.js (App Router) · TypeScript · Tailwind
scripts/    simulación de balance, backup y prueba de restauración
```

### Cómo funciona la sesión en el frontend

Los tokens viven en cookies `httpOnly` y **nunca llegan al JavaScript del navegador**: el frontend
habla con la API desde Server Components y Server Actions. `src/proxy.ts` corre antes de cada
navegación, renueva el access token caducado con el refresh y decide quién puede ver qué. El detalle
está en [ADR-010](ARCHITECTURE.md#adr-010--sesión-en-cookies-httponly-gestionada-en-el-servidor).

El detalle de cada capa y el porqué de cada elección están en [ARCHITECTURE.md](ARCHITECTURE.md).

## Cómo se trabaja aquí

- Una rama y un PR por unidad de trabajo; el CI (lint, tipos, tests, migraciones reversibles y build
  de la imagen) debe estar en verde para mezclar.
- La lógica de HP, XP y racha es pura y determinista: se prueba con tests unitarios, incluidos los
  casos de cambio de zona horaria, día parcialmente cumplido y worker ejecutado dos veces.
- Los valores de balance viven en `backend/app/core/game.py`, nunca incrustados en la lógica.
  Simulación reproducible: `python3 scripts/balance_sim.py`.
- Toda decisión de arquitectura relevante se anota como ADR en [ARCHITECTURE.md](ARCHITECTURE.md).
