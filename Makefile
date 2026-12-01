.PHONY: bootstrap lint typecheck test test-postgres build check api smoke

bootstrap:
	uv sync --locked --all-packages
	npm ci --ignore-scripts

lint:
	uv run --no-sync ruff check .
	uv run --no-sync ruff format --check .
	npm run lint

typecheck:
	uv run --no-sync mypy
	npm run typecheck

test:
	uv run --no-sync pytest
	npm test

test-postgres:
	uv run --no-sync pytest tests/backend

build:
	uv build --all-packages --no-build-isolation
	npm run build

check: lint typecheck test build
	uv lock --check
	python3 scripts/dependency_inventory.py --check

api:
	uv run --no-sync uvicorn parallel_api.app:create_app --factory --host 127.0.0.1 --port 9000

smoke:
	npm run smoke
	uv run --no-sync parallel-bot --check
	uv run --no-sync parallel-worker --check
