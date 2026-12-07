.PHONY: install check lint type test fmt cov security mutation openapi web e2e eval-machine
install:
	cd backend && uv sync --extra dev
lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
type:
	cd backend && uv run mypy src
test:
	cd backend && uv run pytest
fmt:
	cd backend && uv run ruff check --fix . && uv run ruff format .
check: lint type test

cov:
	cd backend && uv run pytest --cov=sdlc_brain --cov-report=json:coverage.json --cov-report=term-missing:skip-covered
	python3 scripts/check_coverage.py backend/coverage.json
security:
	cd backend && uv run bandit -r src -ll -q && uv run pip-audit --skip-editable
	cd frontend && npm audit --audit-level=high
mutation:
	cd backend && rm -rf mutants && uv run mutmut run && uv run mutmut results
openapi:
	cd backend && uv run python -m sdlc_brain.api.openapi
	cd frontend && npm run api:types
web:
	cd frontend && npm run lint && npm run typecheck && npm test && npm run build
e2e:
	cd frontend && npx playwright test --trace off
eval-machine:
	cd backend && uv run python -m sdlc_brain.cli eval --machine-only --out ../out/eval
