# 07 — Testing & CI

Audience: everyone writing code.

The pipeline is a code generator. Code generators fail in two characteristic ways: they emit syntactically invalid output, or they silently change output nobody noticed. Golden files catch the second; `renpy lint` catches the first. Both are mandatory.

---

## 1. Test layout

```
tests/
├── fixtures/
│   ├── vaults/
│   │   ├── drowned-chapel/       Canonical happy path. 2 sessions, 2 cast files.
│   │   ├── minimal/              One file, no frontmatter, no headings.
│   │   ├── empty/                No .md files at all. Must not crash.
│   │   └── adversarial/          Escaping hazards. See §4.
│   └── rpgj.test.toml            Pinned config used by all golden tests.
├── golden/
│   ├── drowned-chapel.ir.json
│   ├── drowned-chapel/*.rpy
│   ├── drowned-chapel.manifest.json
│   └── …
├── unit/
│   ├── test_ids.py
│   ├── test_escape.py            Largest unit suite. See §4.
│   ├── test_overrides.py
│   ├── test_classify.py
│   └── test_validate.py
├── integration/
│   ├── test_pipeline.py          Full parse → render on each fixture.
│   ├── test_determinism.py       See §3.
│   └── test_renpy_lint.py        Skipped when no SDK. Required in CI.
└── conftest.py
```

## 2. Golden files

Every fixture vault has a committed expected IR, expected `.rpy` set, and expected manifest. Tests compare byte-for-byte.

Regenerate with `pytest --update-golden` (a `conftest.py` flag). **A golden diff in a PR must be reviewed as a content change, not waved through.** That is the entire mechanism by which an accidental behaviour change is caught, and it only works if someone reads the diff.

Golden tests pin `tests/fixtures/rpgj.test.toml` explicitly so a default-config change doesn't cascade into unrelated failures.

## 3. Determinism tests

```python
def test_rebuild_is_byte_identical(tmp_path):
    a = run_pipeline(FIXTURE, tmp_path / "a")
    b = run_pipeline(FIXTURE, tmp_path / "b")
    assert dir_digest(a) == dir_digest(b)
```

Plus:

- **No timestamps.** Grep the IR, manifest, and every generated `.rpy` for four-digit years and ISO-8601 patterns; fail on a hit outside a beat's own text. This test exists because "generated at" fields are the single most common way a build stops being reproducible, and they get added with the best intentions.
- **Golden reproducibility across a fresh clone.** CI runs the whole suite with a clean cache directory and `--offline`; that only passes if `cache/llm/` is committed and complete.
- **Freeze idempotence.** `freeze → build → freeze` produces no new `overrides.jsonl` lines.
- **Placeholder stability.** Generated PNGs hash identically across runs (see [06-ASSETS-SPEC §2](06-ASSETS-SPEC.md#2-placeholder-generation) — this is why the font is bundled).

## 4. Escaping tests

`tests/unit/test_escape.py` is the most important unit suite in the project. [04-RENPY-OUTPUT-SPEC §4](04-RENPY-OUTPUT-SPEC.md#4-string-escaping) defines the rules; this suite proves them.

Minimum cases, each asserted to produce a string Ren'Py parses as the intended literal:

| Input | Hazard |
|---|---|
| `He said "no".` | quote |
| `C:\path\to\thing` | backslash |
| `{color=#ff0000}red` | live text tag |
| `[player_name]` | interpolation |
| `{{already escaped}}` | double-escape |
| `**bold** and *italic*` | emphasis conversion |
| `**{color=#f00}nope{/color}**` | tag inside emphasis |
| `line one\nline two` | literal newline |
| `100% sure` | percent |
| `` `code` `` | backtick |
| emoji, CJK, Arabic RTL | non-Latin |
| `""` and `` (empty) | degenerate |
| 5000-char paragraph | length |

The `adversarial/` fixture vault contains all of these in real journal prose and must render, lint clean, and run.

## 5. `renpy lint` in CI

```bash
"$RENPY_SDK/renpy.sh" renpy/ lint --error-code
```

Runs against a project built from each fixture vault. Non-zero exit fails the build.

Locally, `test_renpy_lint.py` skips with a clear message when `$RENPY_SDK` is unset, so contributors without the SDK can still run the suite. **In CI it must not skip** — assert the SDK is present and fail if it isn't, otherwise the check silently evaporates the day the CI image changes.

If the runner has no display, set `SDL_VIDEODRIVER=dummy`.

## 6. Enrichment tests

No network in CI, ever.

- Cached-fixture tests: a small committed cache under `tests/fixtures/cache/` drives `enrich --offline` deterministically.
- Validation tests use hand-written response payloads — a hallucinated speaker, an out-of-bounds polish rewrite, a low-confidence attribution — and assert each is discarded with the right diagnostic. These are pure functions; test them exhaustively, they are where C2 is actually enforced.
- A live smoke test exists but is marked `@pytest.mark.live` and deselected by default.

## 7. CI pipeline

```yaml
# .github/workflows/ci.yml (sketch — WP-0 owns the real file)
jobs:
  test:
    steps:
      - ruff check . && ruff format --check .
      - pytest -m "not live" --cov=rpg_journal
      - rpgj build tests/fixtures/vaults/drowned-chapel --offline
      - "$RENPY_SDK/renpy.sh" renpy/ lint --error-code
      - git diff --exit-code       # rebuild changed nothing tracked
```

The final `git diff --exit-code` is the determinism guarantee expressed as a CI step: if a build mutates a committed file, CI fails.

Ren'Py SDK in CI: cache the download by version. Pin the version in `rpgj.toml`; an SDK upgrade is a deliberate PR, because lint's strictness changes across releases.

## 8. Coverage expectations

Not a percentage target. Specific requirements:

- `render/escape.py` — every branch.
- `ir/ids.py` — collisions, Unicode normalisation, empty input.
- `ir/overrides.py` — apply, diff, orphan detection, prune, idempotent freeze.
- `enrich/validate.py` — every rejection path.
- `parse/classify.py` — every row of the classification table in [02-JOURNAL-FORMAT §4](02-JOURNAL-FORMAT.md#4-block-classification), plus the precedence between rows.

## 9. Manual verification

Automated tests cannot confirm it *reads well*. Before calling a work package done, run `rpgj build` on the fixture and actually play it:

```bash
rpgj build tests/fixtures/vaults/drowned-chapel
"$RENPY_SDK/renpy.sh" renpy/ run
```

Check: text advances, speakers are right, the mechanics toggle works both ways, chapter select jumps correctly, and the placeholders are legible.
