.PHONY: up down migrate seed test logs

up:
	docker compose up --build

down:
	docker compose down

migrate:
	docker compose exec api alembic upgrade head

seed:
	docker compose exec api python -m app.db.seed

test:
	cd backend && .venv/bin/pytest

logs:
	docker compose logs -f
