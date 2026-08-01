# 01 — Architecture

## 1. The pipeline

Four stages. Each reads a file and writes a file. Every stage except `enrich` is fully deterministic.

```
  journal/                       Obsidian vault, Markdown. Author-owned.
     │
     │  rpgj parse
     ▼
  build/story.raw.ir.json        Beats, typed and IDed. No LLM has touched it.
     │
     │  rpgj overrides apply     (implicit; part of every stage after parse)
     ▼
  build/story.ir.json            + human corrections from overrides.jsonl
     │
     │  rpgj enrich              optional; reads/writes cache/llm/
     ▼
  build/story.ir.json            + speaker attribution, polish, scene metadata
     │
     │  rpgj render
     ▼
  renpy/game/generated/*.rpy     machine-owned Ren'Py source
  build/assets.manifest.json     what art this story needs
     │
     │  rpgj assets --emit-placeholders
     ▼
  renpy/game/images/placeholder/*.png
```

`rpgj build` runs all of it.

### Why an IR in the middle

Three reasons, all of which constrain the design:

1. **Reviewability.** You can read `story.ir.json`, see that the LLM assigned a line to the wrong character, and fix it. That is the whole point of D2.
2. **Reproducibility.** The renderer is a pure function of the IR. Given the same IR you get the same `.rpy`, always. Bugs are localised: wrong text is a parse/enrich bug, wrong syntax is a render bug.
3. **Parallel work.** Because the IR is specified up front ([03-IR-SPEC](03-IR-SPEC.md)), the renderer team can build against a hand-written IR fixture while the parser team is still writing the parser.

### Override round-trip

The IR is a build artifact (gitignored), but it is also the review surface. Squaring that:

- You edit `build/story.ir.json` directly — change a `speaker_id`, rewrite a line.
- `rpgj freeze` re-parses the vault cleanly, diffs your edited IR against it, and writes only the deltas to `overrides.jsonl` (committed).
- Every subsequent `parse` reapplies those overrides.

A field carrying `provenance: "human"` is never overwritten by the enrich stage. Human wins, always.

If an overridden beat's source text later changes, its ID changes and the override is orphaned. That is reported as a warning, not an error, and `rpgj overrides prune` removes them. See [03-IR-SPEC §5](03-IR-SPEC.md#5-stable-beat-ids).

## 2. Repository layout

```
rpg-journal/
├── CLAUDE.md                     Agent rules of engagement (read this first)
├── README.md
├── pyproject.toml
├── rpgj.toml                     Project config (see §4)
├── overrides.jsonl               COMMITTED. Human corrections.
├── docs/                         This handoff set.
│
├── src/rpg_journal/
│   ├── cli.py                    Typer app; subcommands only, no logic.
│   ├── config.py                 rpgj.toml loading + defaults.
│   ├── errors.py                 Shared exception types + diagnostic reporting.
│   ├── ir/
│   │   ├── models.py             Pydantic models. THE contract.
│   │   ├── ids.py                Stable beat/scene/chapter ID generation.
│   │   ├── overrides.py          Load, apply, diff, prune.
│   │   └── schema.py             JSON Schema export (`rpgj schema`).
│   ├── parse/
│   │   ├── vault.py              File discovery, ordering, frontmatter.
│   │   ├── blocks.py             Markdown → raw blocks.
│   │   ├── classify.py           Raw block → beat type.
│   │   └── rules.py              User-supplied regex rule evaluation.
│   ├── enrich/
│   │   ├── client.py             Anthropic client + Batches wrapper.
│   │   ├── cache.py              Content-addressed response cache.
│   │   ├── validate.py           Guardrails on LLM output.
│   │   └── tasks/                One module per enrichment task.
│   ├── render/
│   │   ├── renpy.py              IR → .rpy orchestration.
│   │   ├── escape.py             Ren'Py string escaping. Security-critical.
│   │   └── templates/            Jinja2 templates.
│   └── assets/
│       ├── manifest.py           IR → assets.manifest.json.
│       └── placeholders.py       Manifest → placeholder PNGs.
│
├── renpy/                        The Ren'Py project (base dir).
│   └── game/
│       ├── generated/            MACHINE-OWNED. Wiped every render.
│       ├── shell/                HUMAN-OWNED. Screens, theme, replay UI.
│       ├── images/
│       │   ├── placeholder/      Generated. Fallback art.
│       │   ├── bg/               Artist drop-in. Overrides placeholder.
│       │   └── sprite/           Artist drop-in.
│       ├── options.rpy           Human-owned (Ren'Py default, edited once).
│       └── gui.rpy               Human-owned.
│
├── journal/                      The vault. Gitignored by default; the
│                                 author may symlink their real Obsidian vault.
├── build/                        Gitignored. IR + manifest.
├── cache/llm/                    COMMITTED. Makes builds reproducible offline.
└── tests/
    ├── fixtures/vaults/          Sample input vaults.
    ├── golden/                   Expected IR + expected .rpy.
    └── ...
```

### File ownership — do not cross these lines

| Path | Owner | Rule |
|---|---|---|
| `renpy/game/generated/**` | renderer | Wiped and rewritten on every `rpgj render`. Never hand-edit. Renderer must never write outside this dir (plus `images/placeholder/`). |
| `renpy/game/shell/**` | humans (WP-6) | The renderer never touches it. Generated code calls into it. |
| `renpy/game/images/placeholder/**` | asset stage | Regenerated. |
| `renpy/game/images/bg/**`, `sprite/**` | artists | Never generated, never deleted. Real art dropped here wins over placeholders. |
| `overrides.jsonl`, `cache/llm/**` | humans + pipeline, committed | Append-mostly. |
| `build/**` | pipeline, gitignored | Disposable. |

**Renderer safety rule:** before writing, the renderer asserts every output path is under `renpy/game/generated/`. A path escape is a hard error, not a warning. This matters because chapter IDs derive from filenames, and a filename like `../../etc` must not become a write target.

## 3. CLI surface

```
rpgj parse   <vault> [-o build/story.ir.json] [--no-overrides]
rpgj enrich  <ir> [-o <ir>] [--tasks attribute,polish,scene_meta,cast]
                  [--offline] [--dry-run] [--model claude-opus-5]
rpgj render  <ir> [-o renpy/game/generated]
rpgj assets  <ir> [--emit-placeholders] [-o build/assets.manifest.json]
rpgj build   <vault> [--no-llm] [--offline]     # parse → enrich → render → assets
rpgj freeze  <ir>                               # diff edited IR → overrides.jsonl
rpgj overrides prune                            # drop orphaned overrides
rpgj lint                                       # IR validation + renpy lint
rpgj schema  [-o build/ir.schema.json]          # emit JSON Schema for the IR
rpgj doctor                                     # check config, SDK path, API key
```

Global flags: `-v/--verbose`, `-q/--quiet`, `--config <path>`, `--no-color`.

Exit codes: `0` success · `1` user/content error (bad journal, failed validation) · `2` usage error · `3` internal error.

### Determinism guarantees

- `rpgj parse` and `rpgj render` are pure functions of their inputs plus `rpgj.toml`. No clocks, no randomness, no network. Any hashing uses a fixed algorithm; any dict serialisation is key-sorted.
- Generated `.rpy` files carry no timestamps. A rebuild with no input change produces a zero-length `git diff`. This is tested (see [07-TESTING-AND-CI](07-TESTING-AND-CI.md)).
- `rpgj enrich --offline` uses only the committed cache and **fails on a cache miss** rather than calling the API. CI runs in this mode.

## 4. Configuration — `rpgj.toml`

Full example with defaults. Every key is optional.

```toml
[project]
title   = "The Drowned Chapel"
author  = "Chee Leong"
vault   = "journal"
build   = "build"
renpy   = "renpy"

[parse]
# Files matching these globs are skipped entirely.
exclude = ["templates/**", ".obsidian/**", "**/README.md"]
# How chapters are ordered. "frontmatter" uses `session:` / `order:`,
# falling back to filename. "filename" uses natural sort.
order   = "frontmatter"

[parse.rules]
# System-agnostic mechanical detection (D4). Ordered; first match wins.
# Each rule: pattern (Python re, applied to the block's raw text),
# type (beat type to assign), render (show|aside|hidden).
mechanic = [
  { pattern = '^\s*>\s*(Oracle|Ask the Oracle)[:\s]', type = "oracle",   render = "aside" },
  { pattern = '\b(roll(ed)?|d100|d6|2d10)\b',        type = "mechanic", render = "aside" },
  { pattern = '^\s*-\s*\[[ x]\]',                    type = "mechanic", render = "hidden" },
  { pattern = '^\s*\(OOC[:\s]',                      type = "meta",     render = "hidden" },
]

[enrich]
enabled = true
model   = "claude-opus-5"
tasks   = ["cast", "attribute", "scene_meta"]   # "polish" is opt-in
effort  = "medium"

[render]
mode            = "adv"     # "adv" (sprites + text box) or "nvl" (full-screen)
nvl_run_length  = 4         # narration runs ≥ N switch to NVL in adv mode
show_mechanics_default = false

[assets]
bg_size     = [1920, 1080]
sprite_size = [700, 1200]
```

Config affects output, so it is part of the reproducibility contract: golden tests pin a config file.

## 5. Dependencies

Python **3.11+** (the pipeline; unrelated to whatever Python the Ren'Py SDK bundles).

| Package | Used for | Stage |
|---|---|---|
| `pydantic>=2` | IR models, validation, JSON Schema | ir |
| `typer` | CLI | cli |
| `python-frontmatter` | YAML frontmatter | parse |
| `Jinja2` | `.rpy` templates | render |
| `Pillow` | placeholder PNGs | assets |
| `anthropic` | LLM enrichment | enrich |
| `pytest`, `ruff` | dev | — |

Enrichment is an optional extra: `pip install -e ".[llm]"`. The rest of the pipeline must import and run with `anthropic` absent — `rpgj build --no-llm` on a machine with no `anthropic` installed must work.

Ren'Py **8.x SDK** is an external tool, not a Python dependency. Its path comes from `$RENPY_SDK` or `rpgj.toml`. `rpgj doctor` reports whether it is findable.

## 6. Ren'Py invocation

Verified against the Ren'Py CLI documentation:

```bash
"$RENPY_SDK/renpy.sh" renpy/ lint --error-code    # non-zero exit on lint failure
"$RENPY_SDK/renpy.sh" renpy/ compile              # .rpy → .rpyc
"$RENPY_SDK/renpy.sh" renpy/ run                  # play it
```

`--error-code` is what makes lint usable in CI. Confirm the exact flag set against the installed SDK with `renpy.sh --help` — it varies slightly across 8.x point releases, and `rpgj doctor` should surface a mismatch rather than let CI fail cryptically.

If a headless CI runner refuses to start, set `SDL_VIDEODRIVER=dummy`.

**Stale bytecode:** the renderer wipes `generated/` on each run. If a chapter disappears, its `.rpyc` can linger and keep executing. The renderer must delete any `.rpyc` in `generated/` that has no matching `.rpy`.
