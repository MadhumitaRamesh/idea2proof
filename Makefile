.PHONY: setup dev test lint seed reset reset-demo migrate test-email test-sms create-admin

PYTHON ?= $(shell command -v python3.12 || command -v /opt/homebrew/opt/python@3.12/bin/python3.12 || command -v python3)
VENV := backend/.venv
PIP := $(VENV)/bin/pip
PY := $(VENV)/bin/python
ALEMBIC := $(VENV)/bin/alembic
PYTEST := $(VENV)/bin/pytest
RUFF := $(VENV)/bin/ruff

setup:
	@echo "==> Setting up Idea2Proof backend & frontend..."
	@test -f .env || cp .env.example .env
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r backend/requirements.txt
	cd frontend && npm install
	@echo "==> Setup complete. Run 'make migrate' and 'make seed' once PostgreSQL is running."

migrate:
	cd backend && .venv/bin/alembic upgrade head

dev:
	@if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then \
		docker compose up --build; \
	else \
		echo "==> Docker not available; starting local backend (8000) and frontend (5173)..."; \
		(cd backend && .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000) & \
		(cd frontend && npm run dev -- --host 0.0.0.0 --port 5173) & \
		wait; \
	fi

seed:
	cd backend && .venv/bin/python -m app.seed

reset-demo:
	cd backend && .venv/bin/python -m app.seed --reset-demo

reset:
	cd backend && .venv/bin/alembic downgrade base && .venv/bin/alembic upgrade head && .venv/bin/python -m app.seed

test-email:
	@test -n "$(TO)" || (echo "Usage: make test-email TO=you@example.com" && exit 1)
	cd backend && .venv/bin/python -m app.cli test-email --to "$(TO)"

test-sms:
	@test -n "$(TO)" || (echo "Usage: make test-sms TO=+919876543210" && exit 1)
	cd backend && .venv/bin/python -m app.cli test-sms --to "$(TO)"

create-admin:
	@test -n "$(EMAIL)" && test -n "$(NAME)" && test -n "$(ROLE)" || (echo "Usage: make create-admin EMAIL=admin@domain.com NAME='Full Name' ROLE=super_admin|verifier|moderator" && exit 1)
	cd backend && .venv/bin/python -m app.cli create-admin --email "$(EMAIL)" --name "$(NAME)" --role "$(ROLE)"

lint:
	cd backend && .venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests
	cd frontend && npm run lint && npm run format:check

test:
	cd backend && .venv/bin/pytest -v
	cd frontend && npm test -- --run
