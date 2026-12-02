# La API del chat (TRAVEL-014), como el Makefile de triage pero con el uv del workspace (desvío 9).
# Se lanza desde api/ (`make dev`). Los comandos corren en la raíz travel-agency/, donde están uv.lock y logs/: así
# los eventos de la API, del agente y de text2sql caen en la misma carpeta, y /trace y /alerts los encuentran.
.PHONY: install dev run test check

ROOT := ..
PORT := 8200
# Las variables de Ollama, si existe api/.env (copia de .env.example); sin él, los valores por defecto del agente
ENV_FILE := $(if $(wildcard .env),--env-file api/.env,)

install:
	cd $(ROOT) && uv sync

dev:
	cd $(ROOT) && uv run $(ENV_FILE) uvicorn app.main:app --reload --reload-dir api/app --host 127.0.0.1 --port $(PORT)

run:
	cd $(ROOT) && uv run $(ENV_FILE) uvicorn app.main:app --host 127.0.0.1 --port $(PORT)

test:
	cd $(ROOT) && uv run pytest api/tests

check:
	cd $(ROOT) && uv run ruff check api && uv run ruff format --check api && uv run ty check api
