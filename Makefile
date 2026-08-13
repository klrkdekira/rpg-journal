.PHONY: install lint format format-check test check clean

install:
	uv sync --all-extras

lint:
	uv run ruff check .

format:
	uv run ruff format .

format-check:
	uv run ruff format --check .

test:
	uv run pytest -m "not live" --cov=rpg_journal

check: lint format-check test

clean:
	rm -rf build .pytest_cache .ruff_cache .mypy_cache .coverage
	find . -type f \( -name '*.rpyc' -o -name '*.rpybc' \) -delete
	rm -rf game/cache .ren/
