# rpg-journal — agent guidance

Converts a solo-play RPG journal (Obsidian Markdown) into a Ren'Py visual novel
that **replays** the story. Reading experience, not a game. No choices, no dice.

## Start here

1. [docs/00-BRIEF.md](docs/00-BRIEF.md) — scope, non-goals, glossary
2. [docs/08-WORK-PACKAGES.md](docs/08-WORK-PACKAGES.md) — **your task assignment**
3. [docs/09-CONVENTIONS.md](docs/09-CONVENTIONS.md) — rules of engagement
4. [docs/03-IR-SPEC.md](docs/03-IR-SPEC.md) — the contract between every stage

## The pipeline

```
journal/*.md  →  parse  →  story.ir.json  →  enrich (LLM, optional)  →  render  →  renpy/
```

## Rules that break the build if ignored

- **No timestamps in any committed or golden artifact.** Not the IR, not the
  manifest, not a `.rpy` header, not a cache entry. Golden tests compare bytes.
- **Only `ir/models.py` defines the IR.** Need a field? Add it there and to the spec.
- **Only `render/` knows Ren'Py exists.** No `{i}`, no escaped quotes, no `label`
  anywhere else.
- **Only `enrich/` imports `anthropic`, lazily.** `rpgj build --no-llm` must run
  with `anthropic` uninstalled.
- **The renderer writes only under `renpy/game/generated/`.** Assert containment
  before every write; chapter IDs come from filenames.
- **`renpy/game/generated/**` is wiped every build.** Never hand-edit it.
  `renpy/game/shell/**` is human-owned and the renderer never touches it.
- **Content problems are diagnostics, not exceptions.** A messy journal must
  never crash the build. A violated invariant must always raise.
- **`provenance: "human"` is immutable.** The enrich stage skips those fields.

## Model defaults

Enrichment uses `claude-opus-5` with structured outputs and prompt caching.
No `temperature`/`top_p`/`top_k` — they 400. See
[docs/05-ENRICHMENT-SPEC.md](docs/05-ENRICHMENT-SPEC.md).

## Commands

```bash
rpgj build tests/fixtures/vaults/drowned-chapel   # full pipeline
rpgj build --no-llm                               # deterministic, offline
pytest -m "not live"
ruff check . && ruff format --check .
"$RENPY_SDK/renpy.sh" renpy/ lint --error-code    # required; CI runs it
"$RENPY_SDK/renpy.sh" renpy/ run
```

Stay inside the paths your work package owns. If you need a change elsewhere,
describe it rather than making it.
