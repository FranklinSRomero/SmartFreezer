.PHONY: install lint test run alembic-up db-up db-down db-logs

install:
	pip install -e .[dev]

lint:
	ruff check .

test:
	pytest

run:
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

alembic-up:
	alembic upgrade head

db-up:
	@echo "Using $$(command -v podman || echo docker)"; \
	$$(command -v podman || echo docker) run -d \
		--name smartfreezer-db \
		-e POSTGRES_USER=smartfreezer \
		-e POSTGRES_PASSWORD=smartfreezer \
		-e POSTGRES_DB=smartfreezer \
		-p 5432:5432 \
		postgres:16

db-down:
	$$(command -v podman || echo docker) rm -f smartfreezer-db

db-logs:
	$$(command -v podman || echo docker) logs -f smartfreezer-db
