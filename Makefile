.PHONY: install lint test run alembic-up podman-db-up podman-db-down podman-db-logs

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

podman-db-up:
	podman run -d \
		--name smartfreezer-db \
		-e POSTGRES_USER=smartfreezer \
		-e POSTGRES_PASSWORD=smartfreezer \
		-e POSTGRES_DB=smartfreezer \
		-p 5432:5432 \
		postgres:16

podman-db-down:
	podman rm -f smartfreezer-db

podman-db-logs:
	podman logs -f smartfreezer-db
