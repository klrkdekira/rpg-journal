# rpg-journal

Turn a solo-play RPG journal into a Ren'Py visual novel that replays the story.

You keep journaling in Obsidian. `rpgj` reads the vault, separates the story
from the dice, and builds a Ren'Py project you can click through — chapters,
speakers, backgrounds, and an optional layer of mechanical asides you can toggle
on when you want to remember how a scene actually went.

It is a **reading experience, not a game**: no choices, no branching, no rolls.

```
journal/*.md  →  parse  →  story.ir.json  →  enrich (optional)  →  render  →  renpy/
```

The JSON in the middle is the point. It is human-readable and human-editable, so
when the pipeline puts a line in the wrong character's mouth you fix it once and
the fix survives every rebuild.

## Status

**Implementation complete.** Pipeline parsing, IR validation, Jinja2 Ren'Py rendering, asset manifest management, and custom Ren'Py shell GUI are fully implemented.

## Quickstart

```bash
# 1. Install dependencies
uv sync --all-extras

# 2. Build the visual novel from a journal vault
uv run rpgj build tests/fixtures/vaults/drowned-chapel --no-llm

# 3. Launch the game in Ren'Py
make run RENPY_SDK=/path/to/renpy-sdk
```

## Image Management & Resizing

Real art can be placed directly into `renpy/game/images/bg/` (for backgrounds) or `renpy/game/images/sprite/` (for character portraits). The renderer automatically prioritizes real art over generated placeholders.

You can use the image resizing helper tool via `make` or python script:

### Using Makefile Targets

```bash
# Resize a background image to 1920x1080 (saves to renpy/game/images/bg/):
make resize-bg IMG=path/to/my_background.jpg

# Resize a character sprite to 700x1200 (saves to renpy/game/images/sprite/):
make resize-sprite IMG=path/to/hero.png

# Custom dimension resize:
make resize IMG=path/to/art.png WIDTH=800 HEIGHT=600 MODE=cover OUT=output_dir/
```

### Using Python Script Directly

```bash
# Single image or batch folder resizing:
python scripts/resize_images.py path/to/image.jpg --preset bg -o renpy/game/images/bg/
python scripts/resize_images.py path/to/character.png --preset sprite -o renpy/game/images/sprite/
python scripts/resize_images.py path/to/folder/ -w 1920 -H 1080 --mode cover -o renpy/game/images/bg/
```

| Parameter | Meaning |
|---|---|
| `--preset bg` | 1920 × 1080 target dimensions |
| `--preset sprite` | 700 × 1200 target dimensions (preserves RGBA transparency) |
| `--mode cover` | Center-crop & scale to fill exact aspect ratio without stretching (default) |
| `--mode contain` | Scale proportionally and pad remaining space |
| `--mode stretch` | Force non-proportional resize |

## Design decisions

| | |
|---|---|
| Input | Obsidian / Markdown vault. Nothing about the format is mandatory. |
| Conversion | Deterministic parser + optional LLM pass, over a reviewable JSON IR. |
| Art | Placeholders plus an asset manifest, so real art can be dropped in later. |
| RPG system | Agnostic. Mechanical lines are matched by configurable regex rules. |

## Documents

| Doc | Contents |
|---|---|
| [00-BRIEF](docs/00-BRIEF.md) | Scope, non-goals, success criteria, glossary |
| [01-ARCHITECTURE](docs/01-ARCHITECTURE.md) | Pipeline, repo layout, CLI, config, file ownership |
| [02-JOURNAL-FORMAT](docs/02-JOURNAL-FORMAT.md) | Input contract — what the parser understands |
| [03-IR-SPEC](docs/03-IR-SPEC.md) | The intermediate representation |
| [04-RENPY-OUTPUT-SPEC](docs/04-RENPY-OUTPUT-SPEC.md) | Generated Ren'Py, escaping, renderer/shell boundary |
| [05-ENRICHMENT-SPEC](docs/05-ENRICHMENT-SPEC.md) | LLM tasks, caching, guardrails |
| [06-ASSETS-SPEC](docs/06-ASSETS-SPEC.md) | Manifest and placeholder generation |
| [07-TESTING-AND-CI](docs/07-TESTING-AND-CI.md) | Golden files, escaping tests, `renpy lint` |
| [08-WORK-PACKAGES](docs/08-WORK-PACKAGES.md) | Task breakdown with acceptance criteria |
| [09-CONVENTIONS](docs/09-CONVENTIONS.md) | Code standards, boundaries, definition of done |

## Requirements

- Python 3.11+
- Ren'Py 8.x SDK (`$RENPY_SDK`)
- An OpenAI-compatible API key or base URL endpoint, only if you want the LLM enrichment pass
- InvokeAI endpoint, if you want AI image generation
- Remote TTS service credentials, if you want voice generation

## License

MIT
