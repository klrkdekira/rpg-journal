# 09 — Conventions & Rules of Engagement

Read before writing code. These exist so five agents can work in parallel without stepping on each other.

---

## 1. Boundaries

**Stay inside the paths your work package owns** ([08-WORK-PACKAGES](08-WORK-PACKAGES.md)). If you need a change outside them:

- Small and obvious (a type signature, a missing export)? Make it, and say so in your summary.
- Anything else? Don't. Describe what you need and let the owning WP make it.

The one shared file is `src/rpg_journal/errors.py` (WP-0). Add diagnostic codes there freely; don't restructure it.

**Three module boundaries that must not leak:**

1. Only `ir/models.py` defines IR shape. If your stage wants a new field, it goes in the models and in [03-IR-SPEC](03-IR-SPEC.md) — not into a dict you pass around.
2. Only `render/` knows Ren'Py exists. No `{i}` tags, no escaped quotes, no `label` anywhere else.
3. Only `enrich/` imports `anthropic`, and it imports it lazily inside functions. `import rpg_journal.cli` must succeed with `anthropic` uninstalled.

## 2. Python style

- Python 3.11+. Type hints on every public function. `from __future__ import annotations` not needed.
- Ruff for lint and format, configured in `pyproject.toml`. Line length 100. `ruff check` and `ruff format --check` must pass.
- Pydantic v2 for anything crossing a stage boundary; plain dataclasses for internals.
- `pathlib.Path`, never string paths. `Path.is_relative_to()` for containment checks.
- No `print()` in library code. Diagnostics go through the collector; user-facing output goes through the CLI layer.
- Comment density and naming should match the surrounding code. A comment should state a constraint the code can't show — not narrate the next line.

## 3. Determinism

This project is built on byte-comparison. The rules:

- **Never write a timestamp into a committed or golden artifact.** Not the IR, not the manifest, not a `.rpy` header, not a cache entry. Build metadata that needs a clock goes to stderr or `build/build-info.json` (gitignored).
- No `random`, no `uuid4`, no `set` iteration order, no `dict` ordering assumptions beyond insertion order.
- Any hash is `sha256` (or `sha1` where [03-IR-SPEC §5](03-IR-SPEC.md#5-stable-beat-ids) specifies it) over NFC-normalised UTF-8.
- JSON goes through the one canonical serialiser in `ir/`. Do not write your own `json.dumps` call.
- Sort every collection before emitting it. Ordering rules are in [03-IR-SPEC §7](03-IR-SPEC.md#7-determinism-rules).
- No absolute paths in output. Relative, forward slashes, on every platform.

If you add anything nondeterministic, `tests/integration/test_determinism.py` will fail — good. Don't work around it by relaxing the test.

## 4. Error handling

Two categories, handled differently:

**Content problems** — a malformed journal, an unresolvable image, an ambiguous speaker. These are *normal*. Emit a `Diagnostic` and continue with a sensible fallback. The user's journal is not a program; it is allowed to be messy, and the pipeline's job is to cope.

**Programming errors** — a violated invariant, an unreachable branch, a path escape. Raise. Loudly. Immediately.

Never swallow an exception to keep a build going. Never let a content problem crash the build.

Every diagnostic carries a real file and line. A diagnostic the user can't act on is noise.

## 5. Security-relevant code

Three places where journal content becomes executable or a filesystem operation. Treat all input as hostile even though it is the user's own writing — the failure mode is a broken build, and a broken build at session 40 is expensive to debug.

| Location | Rule |
|---|---|
| `render/escape.py` | Escape order is fixed. Emphasis conversion strictly after escaping. Every branch tested. |
| Any file write | Resolve, then assert containment in the owned directory. Filenames derive from journal content. |
| `enrich/validate.py` | Model output is untrusted. Validate references, don't assume. |

## 6. Commits and PRs

- One work package per branch: `wp3-enrichment`.
- Conventional-ish subjects: `parse: handle Obsidian callouts`.
- A PR touching `tests/golden/**` must explain in the description *why* the golden output changed. A golden diff with no explanation is not reviewable, which defeats the purpose of having golden files.
- CI green before review. That includes `renpy lint` and `git diff --exit-code`.

## 7. When the spec is wrong

It will be, somewhere. When you find it:

1. If it's a typo or an obvious gap, fix the doc in your PR alongside the code.
2. If it's a real design problem, **raise it before you build around it.** Say what breaks and what you'd do instead. Don't silently implement something different — another agent is building against the documented version.
3. If it's ambiguous, pick the reading that makes the two neighbouring specs consistent, implement that, and note the interpretation in your summary.

Do not expand scope to fix a problem you noticed on the way past. Note it and keep going.

## 8. Definition of done

A work package is done when all of these hold — not when the code works:

- [ ] Acceptance criteria in [08-WORK-PACKAGES](08-WORK-PACKAGES.md) met
- [ ] `ruff check` and `ruff format --check` clean
- [ ] `pytest -m "not live"` green
- [ ] Golden files updated *and the diff reviewed*, or unchanged
- [ ] Determinism test passes
- [ ] `renpy lint` clean, if the WP affects generated output
- [ ] Docs updated if behaviour diverged from spec
- [ ] Manually played the fixture story once ([07 §9](07-TESTING-AND-CI.md#9-manual-verification)), if the WP affects output

Report honestly. If something is half-done or you skipped a criterion, say which and why. A WP reported as complete that isn't costs the next agent more than an honest partial.
