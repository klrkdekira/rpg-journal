# Agent Rules of Engagement — rpg-journal

Refer to [`docs/09-CONVENTIONS.md`](docs/09-CONVENTIONS.md) for full details before writing code.

## 1. File Ownership & Boundaries
- Only edit paths owned by your Work Package ([docs/08-WORK-PACKAGES.md](docs/08-WORK-PACKAGES.md)).
- **`ir/models.py`** is the ONLY place that defines the IR schema.
- **`render/`** is the ONLY module that knows about Ren'Py syntax.
- **`enrich/`** is the ONLY module that imports `openai` (must be lazy import).
- **`errors.py`** (WP-0) is shared for reporting `Diagnostic` objects.

## 2. Code Quality & Formatting
- Python 3.11+. Type annotations required on public functions.
- Run `ruff check .` and `ruff format --check .` before calling a WP done.
- Use `pathlib.Path` exclusively, never raw string manipulation for paths.
- Pydantic v2 for data crossing stage boundaries; dataclasses internally.

## 3. Determinism
- **NO TIMESTAMPS** in generated `.rpy`, IR, manifests, or committed cache files.
- Deterministic hashing via `sha256` (or `sha1` where IR spec dictates) over UTF-8 NFC text.
- Sort all dictionary keys and collections before serializing JSON.
- JSON output must use the canonical serializer in `ir/`.

## 4. Error Handling
- **Content issues** (malformed markdown, unresolvable asset): emit a `Diagnostic` via `DiagnosticCollector` and fallback gracefully. Do NOT crash.
- **Programming errors** (path escape, schema violation): raise exceptions immediately.

## 5. Security & Containment
- All output file writes must assert path containment within the designated directory (`generated/` or `build/`).

## 6. Definition of Done
1. All WP acceptance criteria met.
2. `ruff check .` and `ruff format --check .` pass.
3. `pytest -m "not live"` passes.
4. Golden files updated/reviewed if relevant.
5. Determinism test passes.
6. `renpy lint` passes if output is affected.
