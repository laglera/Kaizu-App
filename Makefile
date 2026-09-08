# Atajos de desarrollo. `make help` lista todo.
SHELL := /bin/bash
PY := backend/.venv/bin
# El puerto de la API sale del .env para no divergir del frontend (NEXT_PUBLIC_API_URL).
API_PORT := $(shell grep -E "^API_PORT=" .env 2>/dev/null | tail -1 | cut -d= -f2)
API_PORT := $(or $(API_PORT),8000)

.DEFAULT_GOAL := help

.PHONY: help
help: ## Muestra esta ayuda
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# --- Puesta en marcha ---

.PHONY: setup
setup: ## Instala todo (venv del backend + node_modules) y prepara .env
	@test -f .env || cp .env.example .env
	@test -f frontend/.env.local || cp frontend/.env.example frontend/.env.local
	cd backend && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"
	cd frontend && npm install
	@echo "Listo. Ahora: make up && make migrate && make seed"

.PHONY: up
up: ## Levanta Postgres y el almacenamiento local (MinIO)
	docker compose up -d db storage storage-init

.PHONY: down
down: ## Para los servicios (conserva los datos)
	docker compose down

.PHONY: reset-db
reset-db: ## Borra la base de datos y la recrea desde cero
	docker compose down -v db
	$(MAKE) up
	sleep 5
	$(MAKE) migrate
	$(MAKE) seed
	$(MAKE) dev-user

.PHONY: stack
stack: ## Levanta la pila completa en Docker (db, storage, api, worker)
	docker compose up -d --build

# --- Desarrollo ---

.PHONY: api
api: ## Arranca la API en local con recarga automática (puerto: API_PORT del .env)
	cd backend && .venv/bin/uvicorn app.main:app --reload --port $(API_PORT)

.PHONY: worker
worker: ## Arranca el worker de tareas programadas
	cd backend && .venv/bin/python -m app.worker.scheduler

.PHONY: web
web: ## Arranca solo el frontend (necesita `make api` en otra terminal)
	cd frontend && npm run dev

.PHONY: dev
dev: ## Arranca API y frontend juntos, con Postgres y MinIO detrás (Ctrl-C para todo)
	# Existe porque el olvido de siempre es arrancar la web sin la API, y lo que se ve
	# entonces no es un error claro sino un formulario de acceso que no deja entrar.
	# `up` es idempotente: si los contenedores ya están, no hace nada.
	@$(MAKE) up
	@echo "→ API en http://localhost:$(API_PORT) · web en http://localhost:3000"
	@trap 'kill 0' EXIT INT TERM; \
		$(MAKE) api & \
		$(MAKE) web & \
		wait

# --- Base de datos ---

.PHONY: migrate
migrate: ## Aplica las migraciones pendientes
	cd backend && .venv/bin/alembic upgrade head

.PHONY: migration
migration: ## Autogenera una migración: make migration m="mensaje"
	cd backend && PATH="$$PWD/.venv/bin:$$PATH" .venv/bin/alembic revision --autogenerate -m "$(m)"

.PHONY: seed
seed: ## Siembra el catálogo de hábitos predefinidos (idempotente)
	cd backend && .venv/bin/python -m app.db.seed

.PHONY: admin
admin: ## Concede moderación a una cuenta: make admin email=persona@ejemplo.es
	cd backend && .venv/bin/python -m app.db.grant_admin "$(email)"

.PHONY: premium
premium: ## Concede premium a una cuenta: make premium email=persona@ejemplo.es
	cd backend && .venv/bin/python -m app.db.grant_premium "$(email)" $(args)

.PHONY: push-keys
push-keys: ## Genera el par de claves VAPID para las notificaciones push
	cd backend && .venv/bin/python -m app.push_keys

.PHONY: integration-key
integration-key: ## Genera la clave que cifra los tokens de las integraciones (Fase 4)
	cd backend && .venv/bin/python -m app.integration_keys

.PHONY: dev-user
dev-user: ## Crea la cuenta de desarrollo (dev / kaizu-dev-1234), idempotente
	cd backend && .venv/bin/python -m app.db.dev_user $(args)

.PHONY: downgrade
downgrade: ## Revierte la última migración
	cd backend && .venv/bin/alembic downgrade -1

# --- Calidad ---

.PHONY: test
test: ## Ejecuta los tests de backend y frontend
	cd backend && .venv/bin/pytest
	cd frontend && npm test

.PHONY: test-back
test-back: ## Solo los tests del backend
	cd backend && .venv/bin/pytest

.PHONY: test-front
test-front: ## Solo los tests del frontend (sin navegador)
	cd frontend && npm test

.PHONY: e2e
e2e: ## Tests de navegador del frontend (Playwright levanta lo que necesita)
	# La primera vez hace falta el navegador: `cd frontend && npx playwright install chromium`.
	# Compila el frontend en modo producción, así que tarda más que el resto.
	cd frontend && npm run test:e2e

.PHONY: cov
cov: ## Tests con informe de cobertura
	cd backend && .venv/bin/pytest --cov=app --cov-report=term-missing

.PHONY: lint
lint: ## Lint de backend y frontend
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .
	cd frontend && npm run lint && npm run format:check

.PHONY: lockfile
lockfile: ## Regenera frontend/package-lock.json dentro de Linux (ver README)
	# Dos detalles que parecen manías y no lo son:
	#   - Se genera en un directorio con SOLO package.json. Montando `frontend/` entero,
	#     npm lee el `node_modules` que instaló macOS y reproduce en el lockfile justo las
	#     omisiones que se quieren corregir.
	#   - npm 11 dentro del contenedor: npm 10 y npm 11 escriben lockfiles distintos, y
	#     alternarlos produce un diff de miles de líneas en cada instalación. 11 es la que
	#     traen los portátiles del proyecto.
	rm -rf .lockfile-tmp && mkdir -p .lockfile-tmp
	cp frontend/package.json .lockfile-tmp/
	docker run --rm -v "$$PWD/.lockfile-tmp":/app -w /app node:22-bookworm \
		sh -c "npm install -g npm@11 >/dev/null && npm install --package-lock-only"
	mv .lockfile-tmp/package-lock.json frontend/package-lock.json
	rm -rf .lockfile-tmp

.PHONY: format
format: ## Formatea backend y frontend
	cd backend && .venv/bin/ruff check . --fix && .venv/bin/ruff format .
	cd frontend && npm run format

.PHONY: typecheck
typecheck: ## Comprueba tipos del frontend
	cd frontend && npm run typecheck

.PHONY: check
check: lint typecheck test ## Todo lo que exige CI, en local (menos los de navegador: `make e2e`)

# --- Backups (DECISIONS.md §7) ---

.PHONY: backup
backup: ## Vuelca la base de datos a backups/
	./scripts/backup_db.sh

.PHONY: restore-test
restore-test: ## Prueba de restauración: restaura el último backup en una DB temporal
	./scripts/restore_test.sh
