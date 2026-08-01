# 08 — Work Packages

**Find your WP, read its required docs, honour its file ownership, meet its acceptance criteria.**

Read [09-CONVENTIONS](09-CONVENTIONS.md) before writing any code.

---

## Dependency graph

```
WP-0 Scaffold ──┬── WP-1 IR core ──┬── WP-2 Parser ──┐
                │                  ├── WP-3 Enrich ──┤
                │                  ├── WP-4 Renderer ┼── WP-7 Orchestration
                │                  └── WP-5 Assets ──┤
                └────────────────────  WP-6 Shell ───┘
```

- **WP-0 blocks everything.** It is small; do it first, alone.
- **WP-1 blocks 2–5** for imports, but not for design: the IR is fully specified in [03-IR-SPEC](03-IR-SPEC.md), so WP-2/3/4/5 can start against hand-written IR fixtures the moment WP-0 lands, and swap in the real models when WP-1 does.
- **WP-6 is independent** of all Python work. It only needs the three contracts in [04-RENPY-OUTPUT-SPEC §6](04-RENPY-OUTPUT-SPEC.md#6-the-rendershell-boundary). Start it in parallel on day one.
- **WP-7 is last.**

WP-2, WP-3, WP-4, WP-5, and WP-6 own disjoint directories and can run fully concurrently.

---

## WP-0 — Scaffold & CI

**Owns:** `pyproject.toml`, `.github/workflows/`, `src/rpg_journal/{__init__,cli,config,errors}.py`, `rpgj.toml`, `tests/conftest.py`, `tests/fixtures/vaults/`, `CLAUDE.md`
**Blocks:** everything
**Docs:** [01-ARCHITECTURE](01-ARCHITECTURE.md), [07-TESTING-AND-CI](07-TESTING-AND-CI.md)

Build:

1. `pyproject.toml` — Python 3.11+, deps per [01 §5](01-ARCHITECTURE.md#5-dependencies), `[project.optional-dependencies] llm = ["anthropic"]`, entry point `rpgj = "rpg_journal.cli:app"`. Ruff configured.
2. `cli.py` — Typer app with **every** subcommand from [01 §3](01-ARCHITECTURE.md#3-cli-surface) present as a stub raising `NotImplementedError`. Global flags wired. Exit codes wired. Subcommands contain no logic; they call into modules.
3. `config.py` — load `rpgj.toml`, merge with defaults, expose a frozen dataclass, compute `config_digest`.
4. `errors.py` — `Diagnostic(file, line, severity, code, message)`, a collector, and a formatter. Everything else in the codebase reports through this.
5. Fixture vaults: `drowned-chapel` (already committed — extend if needed), `minimal`, `empty`, `adversarial`. The adversarial one must contain every hazard in [07 §4](07-TESTING-AND-CI.md#4-escaping-tests) as natural-looking journal prose.
6. `conftest.py` with the `--update-golden` flag.
7. CI workflow per [07 §7](07-TESTING-AND-CI.md#7-ci-pipeline), including Ren'Py SDK download + cache.
8. `CLAUDE.md` — condense [09-CONVENTIONS](09-CONVENTIONS.md) into repo-root guidance for future agents.

**Done when:** `pip install -e ".[llm,dev]"` works, `rpgj --help` lists every command, `rpgj doctor` reports config + SDK + API-key status, `pytest` collects and passes (trivially), CI is green.

---

## WP-1 — IR core

**Owns:** `src/rpg_journal/ir/**`, `tests/unit/test_ids.py`, `tests/unit/test_overrides.py`
**Depends on:** WP-0
**Docs:** [03-IR-SPEC](03-IR-SPEC.md) — implement it exactly.

Build:

1. `models.py` — Pydantic v2 models for every object in [03](03-IR-SPEC.md). Beats are a discriminated union on `type`. ID fields validated against `^[a-z][a-z0-9_]*$` at the model level. Cross-reference validation (`speaker_id`, `location`) as a model validator on the root.
2. `ids.py` — the algorithm in [03 §5](03-IR-SPEC.md#5-stable-beat-ids). Unicode NFC, whitespace collapse, collision suffixes, chapter/scene ID generation, slugify.
3. `overrides.py` — parse `overrides.jsonl`, apply (setting `provenance: "human"`), detect orphans, `prune`, and `diff` for `freeze`.
4. `schema.py` — JSON Schema export; wire `rpgj schema`.
5. Canonical serialiser: `indent=2, sort_keys=True, ensure_ascii=False`, trailing newline. **One function, used by everyone.** Do not let each module invent its own `json.dumps`.

**Done when:** the golden IR at `tests/golden/drowned-chapel.ir.json` round-trips through load → dump byte-identically; ID tests cover collisions/Unicode/empty; override apply→freeze→apply is idempotent; `rpgj schema` emits valid JSON Schema.

**Note for other WPs:** publish `models.py` early, even incomplete. It is the import everyone is waiting on.

---

## WP-2 — Markdown parser

**Owns:** `src/rpg_journal/parse/**`, `tests/unit/test_classify.py`
**Depends on:** WP-1
**Docs:** [02-JOURNAL-FORMAT](02-JOURNAL-FORMAT.md) (the whole thing), [03-IR-SPEC](03-IR-SPEC.md)

Build:

1. `vault.py` — discovery, exclusion, cast-file detection, total-and-stable chapter ordering, frontmatter.
2. `blocks.py` — Markdown → flat block list with accurate line numbers. **Line numbers must be right**; every diagnostic and override depends on them. Obsidian syntax handling per [02 §7](02-JOURNAL-FORMAT.md#7-wikilinks-embeds-and-other-obsidian-syntax).
3. `classify.py` — the table in [02 §4](02-JOURNAL-FORMAT.md#4-block-classification), in order. Dialogue splitting and deterministic attribution per [02 §5](02-JOURNAL-FORMAT.md#5-dialogue). Best-effort oracle extraction that always keeps `raw`.
4. `rules.py` — evaluate `parse.rules.mechanic` from config before built-in rules. Precompile patterns; a bad regex is a config error with a useful message, not a traceback.
5. Wire `rpgj parse`.

**Done when:** all four fixture vaults parse; `drowned-chapel` matches its golden IR; `empty` produces a valid IR with zero chapters and no crash; every classification-table row and its precedence has a test; diagnostics carry correct file+line.

**Watch for:** the parser must never raise on content. Malformed input produces a diagnostic and a `narration` beat. The `adversarial` fixture is your regression net.

---

## WP-3 — LLM enrichment

**Owns:** `src/rpg_journal/enrich/**`, `tests/fixtures/cache/`
**Depends on:** WP-1
**Docs:** [05-ENRICHMENT-SPEC](05-ENRICHMENT-SPEC.md) — the constraint table in §1 is the spec.

Build:

1. `client.py` — lazy `anthropic` import, single-request and Batches paths, prompt caching, `stop_reason` handling. Model default `claude-opus-5`. No `temperature`/`top_p`/`top_k`.
2. `cache.py` — content-addressed store per [05 §4](05-ENRICHMENT-SPEC.md#4-cache). No timestamps in entries.
3. `tasks/{cast,attribute,scene_meta,polish}.py` — each with `plan()` / `apply()` and a frozen versioned system prompt.
4. `validate.py` — every check in [05 §6](05-ENRICHMENT-SPEC.md#6-output-validation), especially the polish bounds. Pure functions, exhaustively tested.
5. Wire `rpgj enrich` with `--offline`, `--dry-run`, `--tasks`.

**Done when:** `--offline` against the committed fixture cache is deterministic; `--dry-run` prints a readable diff and writes nothing; `rpgj build --no-llm` runs in an environment with `anthropic` uninstalled; every validation rejection path has a test; a beat with `provenance: "human"` is never included in a request.

**The bar for C2:** if you are unsure whether a task could invent content, it can. Add a validator.

---

## WP-4 — Ren'Py renderer

**Owns:** `src/rpg_journal/render/**`, `tests/unit/test_escape.py`
**Depends on:** WP-1
**Docs:** [04-RENPY-OUTPUT-SPEC](04-RENPY-OUTPUT-SPEC.md)

Build:

1. `escape.py` — **write and fully test this first, before anything else in the WP.** [04 §4](04-RENPY-OUTPUT-SPEC.md#4-string-escaping) order exactly; emphasis conversion after escaping.
2. `templates/*.rpy.j2` — characters, images, index, chapter, entry. Jinja autoescape **off** (this is not HTML); all escaping goes through `escape.py`, never through Jinja filters.
3. `renpy.py` — orchestration: wipe `generated/`, path-safety assert, emit files, aside grouping, scene/show/hide logic, NVL runs, stale `.rpyc` cleanup.
4. Wire `rpgj render`.

**Done when:** fixture output matches golden `.rpy` byte-for-byte; `renpy.sh renpy/ lint --error-code` exits 0 for all four fixtures including `adversarial`; every escaping case in [07 §4](07-TESTING-AND-CI.md#4-escaping-tests) passes; a path-escape attempt raises; consecutive asides share one `if` block.

**Hard rule:** the renderer writes only under `renpy/game/generated/`. Assert it.

---

## WP-5 — Assets & placeholders

**Owns:** `src/rpg_journal/assets/**`, `src/rpg_journal/assets/fonts/`
**Depends on:** WP-1
**Docs:** [06-ASSETS-SPEC](06-ASSETS-SPEC.md)

Build:

1. `manifest.py` — walk the IR, collect backgrounds/sprites/inline images, compute `status` from the filesystem, sort by `id`, no timestamps.
2. `placeholders.py` — deterministic Pillow generation per [06 §2](06-ASSETS-SPEC.md#2-placeholder-generation). Bundle a permissively-licensed font and record its licence.
3. Inline-image copy + format conversion.
4. The summary report, including the impact ranking.
5. Wire `rpgj assets`.

**Done when:** the manifest matches golden; placeholder PNGs are byte-identical across runs and across machines; dropping a real file into `images/bg/` flips `status` to `final` on rebuild; nothing is ever written outside `images/placeholder/` and `images/inline/`.

---

## WP-6 — Ren'Py runtime shell

**Owns:** `renpy/game/shell/**`, `renpy/game/options.rpy`, `renpy/game/gui.rpy`, and the Ren'Py project skeleton
**Depends on:** nothing — **start immediately**
**Docs:** [04-RENPY-OUTPUT-SPEC §6 and §7](04-RENPY-OUTPUT-SPEC.md#6-the-rendershell-boundary)

This is Ren'Py script work, no Python pipeline involvement.

Build:

1. A working Ren'Py 8.x project skeleton at `renpy/`.
2. `theme.rpy` — restrained, legible GUI.
3. `mechanics_toggle.rpy` — `persistent.show_mechanics`, `rpgj_init()`, a preferences entry, a hotkey.
4. `chapter_select.rpy` — scrollable screen over `rpgj_chapters`, jumping to chapter and scene labels. Reachable from the main menu and in-game.
5. `replay_controls.rpy` — autoplay defaults, history, skip. No choice menus anywhere.
6. `rpgj_empty` label for the zero-chapter case.

**Develop against a hand-written `generated/` stub** so you are not blocked: two fake chapters, a couple of characters, one aside. Commit the stub under `tests/fixtures/renpy_stub/` — do not leave it in `generated/`, which WP-4 wipes.

**Done when:** the stub project runs; chapter select jumps correctly; the mechanics toggle shows and hides asides; autoplay works; the empty-story path doesn't crash; `renpy lint` is clean.

---

## WP-7 — Orchestration, docs, demo

**Owns:** `rpgj build`/`freeze`/`lint`/`doctor` wiring, `README.md`, `tests/integration/**`
**Depends on:** all of the above
**Docs:** all

Build:

1. `rpgj build` — the full chain with correct flag propagation and a clean progress/summary report.
2. `rpgj freeze` — diff edited IR against a clean re-parse, append to `overrides.jsonl`, idempotent.
3. `rpgj lint` — IR validation plus `renpy lint`.
4. `rpgj doctor` — config, SDK path and version, API key, optional deps.
5. Integration tests: full pipeline per fixture, determinism, freeze round-trip, `renpy lint`.
6. `README.md` — install, quickstart, the authoring conventions from [02](02-JOURNAL-FORMAT.md), the override workflow, the artist handoff from [06 §4](06-ASSETS-SPEC.md#4-handoff-to-real-art).
7. Walk the success criteria in [00-BRIEF §5](00-BRIEF.md#5-success-criteria) one by one and confirm each.

**Done when:** every criterion in [00-BRIEF §5](00-BRIEF.md#5-success-criteria) demonstrably passes, and CI is green including `git diff --exit-code`.

---

## Cross-cutting reminders

| Reminder | Applies to |
|---|---|
| No timestamps in any committed or golden artifact | 1, 3, 4, 5 |
| Only `ir/` defines the IR; nobody else invents fields | 2, 3, 4, 5 |
| Only `render/` knows Ren'Py syntax exists | 2, 3, 5 |
| Content problems are diagnostics, not exceptions | 2, 3 |
| Human provenance is immutable | 1, 3 |
| Stay inside your owned paths; propose changes elsewhere | all |
