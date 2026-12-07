.PHONY: install check lint type test fmt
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
