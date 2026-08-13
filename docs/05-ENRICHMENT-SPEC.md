# 05 — LLM Enrichment Spec

Audience: WP-3.

The enrich stage reads an IR and writes the same IR with more fields filled in. It is **optional, cached, bounded, and auditable** — in that order of importance.

---

## 1. Non-negotiable constraints

| # | Constraint | Enforced by |
|---|---|---|
| C1 | The pipeline must work with `--no-llm`. | The `openai` import is lazy and lives only under `enrich/`. `rpgj build --no-llm` must run on a machine where `openai` is not installed. |
| C2 | The model never invents story content. | Task design (§3) + output validation (§6). Tasks are classification and rewriting, never generation. |
| C3 | Builds are reproducible offline. | Content-addressed cache, committed to the repo. `--offline` fails on a miss rather than calling out. |
| C4 | Human edits are never overwritten. | Any field with `provenance: "human"` is skipped. Checked before the request is built, so we don't even pay for it. |
| C5 | Every LLM-written field is traceable. | `provenance[field] = "llm"`, plus a cache entry keyed by the exact prompt that produced it. |
| C6 | Nothing is written without review being possible. | `--dry-run` prints a side-by-side diff and writes nothing. |

C2 is the one that matters most to the user. This is *their* journal — a model that quietly improves a scene by adding a detail that never happened in play has destroyed the artifact. Prefer a beat left unenriched over a beat enriched wrongly.

## 2. Client setup

```python
import openai

client = openai.OpenAI(
    api_key=cfg.api_key or os.getenv("OPENAI_API_KEY"),
    base_url=cfg.base_url
    or os.getenv("OPENAI_BASE_URL"),  # allows pointing to local/custom endpoints
)
```

Default model: **`gpt-4o`**. Configurable via `rpgj.toml` `[enrich].model` or `--model`. You can also configure `[enrich].base_url` or `OPENAI_BASE_URL` to target any OpenAI-compatible server (e.g. LocalAI, vLLM, Ollama, LM Studio).

Request shape for a single call:

```python
resp = client.messages.create(
    model=cfg.model,
    max_tokens=8000,
    system=[
        {
            "type": "text",
            "text": TASK_SYSTEM_PROMPT,  # frozen per task+version
            "cache_control": {"type": "ephemeral"},
        }
    ],
    output_config={
        "effort": cfg.effort,  # "low" | "medium" | "high" | "xhigh" | "max"
        "format": {"type": "json_schema", "schema": TASK_SCHEMA},
    },
    messages=[{"role": "user", "content": payload}],
)
```

Notes:

- **No `temperature`, `top_p`, or `top_k`.** They are rejected with a 400 on `claude-opus-5`.
- Thinking is on by default on `claude-opus-5`; `max_tokens` caps thinking *plus* output, hence the generous 8000. Do not tune it down without re-testing for truncation (`stop_reason == "max_tokens"`).
- `effort` defaults to `medium` for these tasks — they are classification over short spans, not deep reasoning. `attribute` on a hard scene may warrant `high`.
- Structured output via `output_config.format` means no JSON-from-prose parsing. Use it for every task.
- Check `stop_reason` before reading `content`. `"refusal"` and `"max_tokens"` are both possible; treat either as "this chunk did not enrich", log it, and move on. A refusal on a dark scene in a horror campaign is plausible and must not fail the build.

### Prompt caching

The task system prompt is frozen per `(task, prompt_version)` and carries `cache_control`. Put the stable content first, per the render order `tools → system → messages`: system prompt (stable) → cast list (stable per story) → the chunk being enriched (volatile). Verify with `resp.usage.cache_read_input_tokens`; if it is zero across a run, something volatile has crept into the prefix.

The system prompt must contain **no timestamps, no chunk indices, no counts** — the classic silent cache invalidators.

### Batches for bulk work

A full-vault enrich is hundreds of independent chunks with no ordering dependency — exactly the Batches API's shape, at 50% of standard price:

```python
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

batch = client.messages.batches.create(
    requests=[
        Request(custom_id=chunk.cache_key, params=MessageCreateParamsNonStreaming(...))
        for chunk in chunks
    ]
)
```

Poll `batches.retrieve(id).processing_status` until `"ended"`, then stream `batches.results(id)`.

**Results come back in arbitrary order — key by `custom_id`, never by position.** Using the cache key as the `custom_id` means results drop straight into the cache with no bookkeeping.

Use batches when `len(chunks) > cfg.batch_threshold` (default 20); otherwise fire sequential requests, which are faster for a small incremental enrich. `--no-batch` forces sequential.

## 3. Tasks

Each task is a module under `enrich/tasks/` exposing `plan(ir) -> list[Chunk]` and `apply(ir, results) -> ir`. Tasks run in the order below, because later ones use earlier ones' output.

### 3.1 `cast` — build the character list

**Input:** all `dialogue.attribution_hint` values, all proper nouns from narration, plus existing `characters[]`.
**Output:** new characters with `id`, `name`, `aliases`.
**Writes:** `characters[]` entries with `provenance: "llm"`.

Runs first so `attribute` has a roster to pick from. Never overwrites a character that came from a cast file.

### 3.2 `attribute` — assign speakers to dialogue

**Input:** a window of ±6 beats around each `dialogue` beat with `speaker_id == null`, plus the scene's cast and the full character roster.
**Output:** `{beat_id: speaker_id | null, confidence: float}`.
**Writes:** `dialogue.speaker_id`.

The highest-value task by far. Constraints in the prompt:

- The speaker **must** be one of the supplied character IDs, or `null`. Inventing a character here is the failure mode to design against.
- Returning `null` is explicitly correct when genuinely ambiguous, and the prompt says so. A null renders as narration, which is fine; a wrong attribution puts words in the wrong character's mouth, which is not.
- Results with `confidence < 0.6` are discarded (treated as null) and reported so the author can add an override.

### 3.3 `scene_meta` — location, mood, titles

**Input:** each scene's beats (text only), plus the known location list.
**Output:** `{scene_id, location_id | new_location, mood, title}`.
**Writes:** `scene.location`, `scene.mood`, `scene.title` (only if null), and new `locations[]` entries with a `prompt_hint`.

`prompt_hint` is the one place the model writes genuinely new prose — a short visual description for the asset manifest. That is safe because it never reaches the player; it reaches an artist.

### 3.4 `polish` — rewrite journal shorthand into readable narration

**Opt-in. Not in the default task list.** This is the only task that touches text the player reads, so it is the only one that can damage the artifact.

**Input:** one `narration` beat plus ±3 beats of context.
**Output:** `{beat_id, text, changed: bool}`.
**Writes:** `narration.text`, `provenance: "llm"`. The original is retained as `provenance_original.text` so a diff is always possible.

Hard bounds, enforced in validation (§6), not just requested in the prompt:

- No new proper nouns. Every capitalised token in the output must appear in the input, the cast list, or the location list.
- No new numbers.
- Length within 0.5×–1.8× the original.
- Sentence count within ±2.
- No new quoted spans (polish must not invent dialogue).

Any violation → discard the rewrite, keep the original, emit `W-POLISH-REJECTED`. Rejection is cheap; a fabricated detail is not.

## 4. Cache

```
cache/llm/{task}/{sha256(cache_key)[:2]}/{sha256(cache_key)}.json
```

```python
cache_key = json.dumps(
    {
        "task": task_name,
        "prompt_version": PROMPT_VERSION,  # bumped by hand when the prompt changes
        "model": model_id,
        "effort": effort,
        "schema_digest": sha256_of_output_schema,
        "payload": chunk_payload,  # the exact user content
    },
    sort_keys=True,
    ensure_ascii=False,
)
```

Stored entry:

```json
{
  "cache_key_digest": "…",
  "task": "attribute",
  "prompt_version": 3,
  "model": "claude-opus-5",
  "response": { … parsed structured output … },
  "usage": {"input_tokens": 1840, "output_tokens": 96, "cache_read_input_tokens": 1600}
}
```

- The cache is **committed to git**. It is what makes CI and a fresh clone reproducible without an API key.
- No timestamps in the stored entry — they would churn the diff on every run.
- Bumping `PROMPT_VERSION` invalidates every entry for that task by design. Stale entries are not auto-deleted; `rpgj cache prune` removes entries no current chunk maps to.
- `--offline` on a miss: hard error naming the missing chunk and the beat it belongs to.

## 5. Modes

| Invocation | Behaviour |
|---|---|
| `rpgj enrich <ir>` | Cache-first; call the API on misses; write results. |
| `rpgj enrich --offline` | Cache-only. Miss = error. **CI uses this.** |
| `rpgj enrich --dry-run` | Compute, print a unified diff of every field that would change, write nothing. |
| `rpgj build --no-llm` | Skip the stage entirely. |
| `rpgj enrich --tasks attribute` | Run a subset. |

## 6. Output validation

Every response passes through `enrich/validate.py` before touching the IR. Structured outputs guarantee the *shape*; validation guarantees the *semantics*.

| Check | On failure |
|---|---|
| `beat_id` exists in the IR | discard, `W-ENRICH-UNKNOWN-BEAT` |
| `speaker_id` is a known character or null | discard, `W-ENRICH-INVALID-SPEAKER` |
| `location_id` is known, or is a well-formed new location | discard |
| Target field has `provenance: "human"` | skip silently (C4 — should already have been filtered at plan time) |
| `polish` bounds (§3.4) | discard, `W-POLISH-REJECTED` |
| `confidence` below task threshold | discard, `I-ENRICH-LOW-CONFIDENCE` |

Discards are never fatal. The worst outcome of a fully failed enrich stage is the `--no-llm` output, which is a working game.

## 7. Cost and observability

Log per run, to stderr: chunks planned, cache hits, API calls, input/output tokens, cache-read tokens, and — when using batches — the batch ID. Users are spending their own money; make it visible.

Rough sizing for a 40-session vault (~4000 beats): ~600 chunks. With prompt caching and the Batches API, the dominant cost is the cached system prefix read at ~0.1×. Re-runs after the first are near-free because of the cache. Do not add a spend cap by default; do print the totals.
