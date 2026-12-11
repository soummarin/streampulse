.PHONY: up down logs test test-unit lint dbt-test reset env lock validate
up:        ## build and start everything
	docker compose up -d --build
down:
	docker compose down
reset:     ## stop and DELETE all data volumes
	docker compose down -v
logs:
	docker compose logs -f --tail=100
lint:
	ruff check . && cd frontend && npm run lint && npm run typecheck
test-unit:
	pytest tests/unit backend/tests
test:
	pytest && cd frontend && npm test
dbt-test:
	docker compose exec airflow-scheduler /home/airflow/dbt_venv/bin/dbt test --project-dir /opt/dbt --profiles-dir /opt/dbt
env:       ## create .env with generated secrets
	./scripts/init-env.sh
lock:      ## generate + verify frontend/package-lock.json
	./scripts/lock-frontend.sh
validate:  ## staged local validation (static / unit / frontend / compose)
	./scripts/validate.sh
