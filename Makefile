.PHONY: up down migrate seed test logs claim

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

# Move the pre-accounts library into your account, once, after signing up in the phone app:
#   make claim EMAIL=you@example.com
claim:
	docker compose exec api python -m app.accounts.claim $(EMAIL)
