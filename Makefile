.PHONY: help up down restart build test lint migrate logs shell scaffold keys

SHELL := /bin/bash
SERVICES := identity-service api-gateway audit-service service-registry \
            application-engine notification-service document-service

# Default target
help:
	@echo ""
	@echo "  ╔══════════════════════════════════════════════════════╗"
	@echo "  ║       E-Services Platform — Developer CLI            ║"
	@echo "  ╚══════════════════════════════════════════════════════╝"
	@echo ""
	@echo "  make up                  Start all services (docker-compose)"
	@echo "  make down                Stop all services"
	@echo "  make restart             Restart all services"
	@echo "  make build               Build all Docker images"
	@echo "  make test                Run all service tests"
	@echo "  make lint                Run flake8 + black check across services"
	@echo "  make migrate             Run Alembic migrations for all services"
	@echo "  make logs [SVC=name]     Tail logs (optionally for a single service)"
	@echo "  make shell SVC=name      Open a bash shell in a running service"
	@echo "  make scaffold SVC=name   Scaffold a new microservice"
	@echo "  make keys                Generate RSA keys for JWT signing"
	@echo "  make clean               Remove all containers, volumes, networks"
	@echo ""

# ---- Compose Targets ----------------------------------------

up:
	@cp -n .env.example .env 2>/dev/null || true
	docker compose up --build -d
	@echo "✅  All services started. API Gateway: http://localhost:8000"

down:
	docker compose down

restart:
	docker compose down && docker compose up --build -d

build:
	docker compose build

logs:
ifdef SVC
	docker compose logs -f $(SVC)
else
	docker compose logs -f
endif

shell:
ifndef SVC
	$(error SVC is required. Usage: make shell SVC=identity-service)
endif
	docker compose exec $(SVC) bash

clean:
	docker compose down -v --remove-orphans
	docker system prune -f

# ---- Testing ------------------------------------------------

test:
	@echo "🧪  Running tests for all services..."
	@for svc in $(SERVICES); do \
		echo ""; \
		echo "──── Testing $$svc ────"; \
		if [ -f "$$svc/requirements.txt" ]; then \
			cd $$svc && python -m pytest tests/ -v --tb=short 2>&1 || true; cd ..; \
		fi; \
	done

test-svc:
ifndef SVC
	$(error SVC is required. Usage: make test-svc SVC=identity-service)
endif
	cd $(SVC) && python -m pytest tests/ -v --cov=app --cov-report=term-missing

# ---- Code Quality -------------------------------------------

lint:
	@echo "🔍  Linting all services..."
	@for svc in $(SERVICES); do \
		if [ -d "$$svc/app" ]; then \
			echo "── $$svc ──"; \
			python -m black --check $$svc/app/ 2>&1 || true; \
			python -m flake8 $$svc/app/ --max-line-length=100 2>&1 || true; \
		fi; \
	done

format:
	@for svc in $(SERVICES); do \
		if [ -d "$$svc/app" ]; then \
			python -m black $$svc/app/; \
		fi; \
	done

# ---- Database Migrations ------------------------------------

migrate:
	@echo "🗄️  Running migrations..."
	@for svc in identity-service audit-service service-registry application-engine \
	            notification-service document-service; do \
		if [ -f "$$svc/alembic.ini" ]; then \
			echo "── Migrating $$svc ──"; \
			cd $$svc && alembic upgrade head 2>&1 || true; cd ..; \
		fi; \
	done

migrate-svc:
ifndef SVC
	$(error SVC is required. Usage: make migrate-svc SVC=identity-service)
endif
	cd $(SVC) && alembic upgrade head

revision:
ifndef SVC
	$(error SVC is required. Usage: make revision SVC=identity-service MSG="add users table")
endif
ifndef MSG
	$(error MSG is required. Usage: make revision SVC=identity-service MSG="add users table")
endif
	cd $(SVC) && alembic revision --autogenerate -m "$(MSG)"

# ---- Key Generation -----------------------------------------

keys:
	@echo "🔑  Generating RSA-2048 key pair for JWT signing..."
	@mkdir -p secrets/
	@openssl genrsa -out secrets/jwt_private.pem 2048
	@openssl rsa -in secrets/jwt_private.pem -pubout -out secrets/jwt_public.pem
	@echo "✅  Keys generated in secrets/"
	@echo "    Mount these as Docker secrets or set JWT_PRIVATE_KEY_PATH / JWT_PUBLIC_KEY_PATH"

# ---- Scaffold New Service -----------------------------------

scaffold:
ifndef SVC
	$(error SVC is required. Usage: make scaffold SVC=my-new-service)
endif
	@bash scripts/scaffold_service.sh $(SVC)
