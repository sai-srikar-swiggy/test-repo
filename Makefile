.PHONY: help up down build restart logs shell-backend shell-db migrate migrate-create test lint format clean backup

DOCKER_COMPOSE = docker compose
BACKEND = $(DOCKER_COMPOSE) exec backend

help:
	@echo "Trading Terminal – Make targets"
	@echo ""
	@echo "  up              Start all services"
	@echo "  down            Stop all services"
	@echo "  build           Rebuild all images"
	@echo "  restart         Restart all services"
	@echo "  logs            Tail all logs"
	@echo "  logs-backend    Tail backend logs only"
	@echo "  shell-backend   Shell into backend container"
	@echo "  shell-db        psql shell into postgres"
	@echo "  migrate         Run Alembic migrations"
	@echo "  migrate-create  Create a new migration (MSG=your_message)"
	@echo "  test            Run backend tests"
	@echo "  lint            Run ruff linter"
	@echo "  format          Run ruff formatter"
	@echo "  clean           Remove containers and volumes (DESTRUCTIVE)"
	@echo "  backup          Backup postgres database"
	@echo "  setup           Initial project setup"

up:
	@cp -n .env.example .env 2>/dev/null || true
	$(DOCKER_COMPOSE) up -d

down:
	$(DOCKER_COMPOSE) down

build:
	$(DOCKER_COMPOSE) build --no-cache

restart:
	$(DOCKER_COMPOSE) restart

logs:
	$(DOCKER_COMPOSE) logs -f

logs-backend:
	$(DOCKER_COMPOSE) logs -f backend

logs-worker:
	$(DOCKER_COMPOSE) logs -f celery_worker

shell-backend:
	$(BACKEND) bash

shell-db:
	$(DOCKER_COMPOSE) exec postgres psql -U trader -d trading_terminal

migrate:
	$(BACKEND) alembic upgrade head

migrate-create:
	$(BACKEND) alembic revision --autogenerate -m "$(MSG)"

migrate-down:
	$(BACKEND) alembic downgrade -1

test:
	$(BACKEND) pytest tests/ -v --cov=app --cov-report=term-missing

lint:
	$(BACKEND) ruff check app/

format:
	$(BACKEND) ruff format app/

typecheck:
	$(BACKEND) mypy app/

clean:
	@read -p "This will delete all containers AND volumes. Continue? [y/N] " confirm && \
	[ "$$confirm" = "y" ] && $(DOCKER_COMPOSE) down -v --remove-orphans || echo "Aborted."

backup:
	@mkdir -p backups
	$(DOCKER_COMPOSE) exec -T postgres pg_dump -U trader trading_terminal | gzip > backups/backup_$(shell date +%Y%m%d_%H%M%S).sql.gz
	@echo "Backup saved to backups/"

setup:
	@echo "→ Copying .env.example to .env..."
	@cp -n .env.example .env || echo ".env already exists, skipping."
	@echo "→ Creating log directory..."
	@mkdir -p logs
	@echo "→ Building images..."
	$(DOCKER_COMPOSE) build
	@echo "→ Starting services..."
	$(DOCKER_COMPOSE) up -d
	@echo "→ Waiting for postgres to be ready..."
	@sleep 5
	@echo "→ Running migrations..."
	$(BACKEND) alembic upgrade head
	@echo ""
	@echo "✓ Trading Terminal is up."
	@echo "  Backend API:  http://localhost:8000/docs"
	@echo "  Frontend:     http://localhost:3000"
	@echo "  Jupyter:      http://localhost:8888"
	@echo "  Flower:       http://localhost:5555"
