.PHONY: run test lint format typecheck check migrate-super-admin migrate-tenant demo-env provision migrate-all

SUPER_DSN ?= postgresql://canning:canning@localhost:5432/canning_maintenance
TENANT_DSN ?= postgresql://canning:canning@localhost:5432/tenant_demo

DB_HOST ?= localhost
DB_PORT ?= 5432
MAINTENANCE_USER ?= canning
MAINTENANCE_PASSWORD ?= canning
SUPER_ADMIN_DBNAME ?= canning_maintenance
ENCRYPTION_KEY ?=

ifneq (,$(wildcard .env))
include .env
export
endif

run:
	uv run uvicorn canning_erp.interfaces.http.app:create_app --factory --reload

test:
	uv run pytest -q

lint:
	uv run ruff check . && uv run ruff format --check .

format:
	uv run ruff format . && uv run ruff check --fix .

typecheck:
	uv run mypy

check: lint typecheck test

migrate-super-admin:
	ALEMBIC_DSN=$(SUPER_DSN) uv run alembic -n super_admin upgrade head

migrate-tenant:
	ALEMBIC_DSN=$(TENANT_DSN) uv run alembic -n tenant upgrade head

## demo-env: чистые БД без данных (super_admin + tenant схема, tenant_seed не гоняем)
demo-env:
	docker compose exec -T postgres psql -U canning \
	  -c "DROP DATABASE IF EXISTS canning_maintenance;" \
	  -c "DROP DATABASE IF EXISTS tenant_demo;" \
	  -c "CREATE DATABASE canning_maintenance;" \
	  -c "CREATE DATABASE tenant_demo;"
	$(MAKE) migrate-super-admin
	$(MAKE) migrate-tenant

## provision: make provision ARGS="--slug demo --admin-email admin@demo.erp --admin-pass '...'"
provision:
	DB_HOST=$(DB_HOST) DB_PORT=$(DB_PORT) \
	MAINTENANCE_USER=$(MAINTENANCE_USER) MAINTENANCE_PASSWORD=$(MAINTENANCE_PASSWORD) \
	SUPER_ADMIN_DBNAME=$(SUPER_ADMIN_DBNAME) \
	ENCRYPTION_KEY=$(ENCRYPTION_KEY) \
	uv run python -m canning_erp.interfaces.cli provision $(ARGS)

migrate-all:
	DB_HOST=$(DB_HOST) DB_PORT=$(DB_PORT) \
	MAINTENANCE_USER=$(MAINTENANCE_USER) MAINTENANCE_PASSWORD=$(MAINTENANCE_PASSWORD) \
	SUPER_ADMIN_DBNAME=$(SUPER_ADMIN_DBNAME) \
	uv run python -m canning_erp.interfaces.cli migrate-all
