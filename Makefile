-include .env
export

VAULT ?= tests/fixtures/vaults/drowned-chapel

.PHONY: install lint format format-check test check build run clean resize-bg resize-sprite resize

install:
	uv sync --all-extras

build:
	uv run rpgj build $(VAULT)

RENPY_BIN ?= $(if $(wildcard $(RENPY_SDK)/renpy.sh),$(RENPY_SDK)/renpy.sh,$(if $(RENPY_SDK),$(RENPY_SDK),renpy))

run:
	$(RENPY_BIN) renpy run


lint:
	uv run ruff check .

format:
	uv run ruff format .

format-check:
	uv run ruff format --check .

test:
	uv run pytest -m "not live" --cov=rpg_journal

check: lint format-check test

# Image resizing targets
# Usage: make resize-bg IMG=path/to/image.jpg
resize-bg:
	@if [ -z "$(IMG)" ]; then echo "Error: Please specify IMG=path/to/image.jpg"; exit 1; fi
	uv run python scripts/resize_images.py $(IMG) --preset bg -o renpy/game/images/bg/

# Usage: make resize-sprite IMG=path/to/character.png
resize-sprite:
	@if [ -z "$(IMG)" ]; then echo "Error: Please specify IMG=path/to/character.png"; exit 1; fi
	uv run python scripts/resize_images.py $(IMG) --preset sprite -o renpy/game/images/sprite/

# Custom resize usage: make resize IMG=path/to/image.png WIDTH=800 HEIGHT=600 [MODE=cover|contain|stretch] [OUT=dir]
MODE ?= cover
OUT ?= renpy/game/images/
resize:
	@if [ -z "$(IMG)" ] || [ -z "$(WIDTH)" ] || [ -z "$(HEIGHT)" ]; then \
		echo "Error: Usage: make resize IMG=file.png WIDTH=800 HEIGHT=600 [MODE=cover] [OUT=path]"; exit 1; \
	fi
	uv run python scripts/resize_images.py $(IMG) -w $(WIDTH) -H $(HEIGHT) -m $(MODE) -o $(OUT)

clean:
	rm -rf build .pytest_cache .ruff_cache .mypy_cache .coverage
	find . -type f \( -name '*.rpyc' -o -name '*.rpybc' \) -delete
	rm -rf renpy/game/cache renpy/game/saves renpy/game/generated renpy/game/images/placeholder
	rm -f renpy/game/log.txt renpy/game/errors.txt renpy/game/traceback.txt
