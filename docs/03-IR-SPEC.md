# 03 — Intermediate Representation Spec

**This is the contract between every stage. Read it even if you are not building the IR module.**

`ir_version` is `"1.0"`. A consumer that reads an IR with a different major version must refuse to run rather than guess.

The normative definition is the Pydantic model set in `src/rpg_journal/ir/models.py` (WP-1). `rpgj schema` exports JSON Schema from it. This document is the human-readable version; if they disagree, the models win and this doc is a bug.

---

## 1. Top level

```json
{
  "ir_version": "1.0",
  "story": {
    "title": "The Drowned Chapel",
    "author": "Chee Leong",
    "source": { "vault": "journal", "file_count": 6, "config_digest": "sha256:7f3a…" }
  },
  "characters": [ … ],
  "locations":  [ … ],
  "chapters":   [ … ],
  "diagnostics": [ … ]
}
```

`story.source.config_digest` is a hash of the effective `rpgj.toml`. It exists so a golden-test failure can be attributed to a config change rather than a code change. It contains no timestamps — see §7.

## 2. Character

```json
{
  "id": "kael",
  "name": "Kael Ardan",
  "aliases": ["Kael", "K.", "the sellsword"],
  "color": "#c8ffc8",
  "portrait": "kael",
  "is_pc": true,
  "description": "A sellsword with a debt he doesn't talk about.",
  "provenance": { "name": "journal", "color": "derived", "description": "journal" }
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | `str` | `^[a-z][a-z0-9_]*$`. Becomes part of a Ren'Py identifier — validated, not sanitised-and-hoped. |
| `name` | `str` | Display name. |
| `aliases` | `list[str]` | Used for attribution matching. |
| `color` | `str` | `#rrggbb`. Derived from `sha256(id)` if unspecified, so it is stable. |
| `portrait` | `str \| null` | Asset base name. `null` → narrator-style, no sprite. |
| `is_pc` | `bool` | The player character gets `thought` beats. |
| `provenance` | `dict[str, str]` | Per-field: `journal` \| `llm` \| `human` \| `derived`. |

## 3. Location

```json
{
  "id": "drowned_chapel",
  "name": "The Drowned Chapel",
  "background": "bg_drowned_chapel",
  "prompt_hint": "flooded gothic chapel interior, waist-deep black water, dim green light",
  "provenance": { "prompt_hint": "llm" }
}
```

`prompt_hint` is not used by the renderer. It flows into the asset manifest so an artist — or a later image-generation stage — knows what the scene looks like without reading the journal.

## 4. Chapter → Scene → Beat

```json
{
  "id": "s04_drowned_chapel",
  "title": "The Drowned Chapel",
  "order": 4,
  "date": "2026-03-14",
  "source": { "file": "Sessions/04 Drowned Chapel.md" },
  "frontmatter": { "tags": ["kael", "reliquary"] },
  "scenes": [
    {
      "id": "s04_drowned_chapel__sc01",
      "title": "Approaching the doors",
      "location": "drowned_chapel",
      "mood": "tense",
      "cast": ["kael"],
      "beats": [ … ]
    }
  ]
}
```

Scene boundaries come from `##` headings, `---` breaks, or a location change. A chapter always has at least one scene; if the journal has no headings, it is one implicit scene with `title: null`.

### Beat — the common envelope

Every beat, regardless of type:

```json
{
  "id": "s04_drowned_chapel-a1b2c3d4",
  "type": "narration",
  "render": "show",
  "source": { "file": "Sessions/04 Drowned Chapel.md", "line": 14 },
  "provenance": { "text": "journal" },
  "tags": [],
  "links": []
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | `str` | Stable across runs. See §5. |
| `type` | enum | `narration` \| `dialogue` \| `thought` \| `oracle` \| `mechanic` \| `meta` \| `image` |
| `render` | enum | `show` (always rendered) \| `aside` (only when the player enables mechanics) \| `hidden` (never rendered; kept for round-tripping) |
| `source` | object | File + line. Required. Every diagnostic and every override traces back through this. |
| `provenance` | `dict[str,str]` | Per-field origin. A field marked `human` is immutable to the enrich stage. |
| `tags`, `links` | `list[str]` | From `#tag` and `[[wikilink]]`. |

### Type-specific fields

**`narration`** — `text: str`

**`dialogue`** — `text: str`, `speaker_id: str | null`, `attribution_hint: str | null`, `tone: str | null`
`speaker_id` must reference a character in `characters[]` or be `null`. A dangling reference is a validation error.

**`thought`** — `text: str`, `speaker_id: str | null` (defaults to the PC)

**`oracle`** — `raw: str` (required), `question: str | null`, `answer: str | null`, `roll: int | null`, `table: str | null`
`raw` is required precisely because the structured fields are best-effort. The renderer falls back to `raw`.

**`mechanic`** — `raw: str` (required), `subtype: str | null` (whatever the matching config rule named itself)

**`meta`** — `text: str`

**`image`** — `asset_id: str`, `source_path: str`, `caption: str | null`

### What the IR does *not* contain

No Ren'Py syntax. No escaped strings. No `label`s, no `scene` statements, no text tags. The IR holds plain Unicode text with Markdown emphasis preserved. All Ren'Py-specific transformation happens in the renderer, which is the only module allowed to know Ren'Py exists.

This is the single most important boundary in the codebase. If you find yourself putting `{i}` or `\"` in the IR, stop.

## 5. Stable beat IDs

```
beat.id = f"{chapter.id}-{sha1(normalized_text).hexdigest()[:8]}"
```

where `normalized_text` is the beat's primary text field (`text` or `raw`), with:
whitespace collapsed to single spaces, leading/trailing whitespace stripped, Unicode NFC-normalised, and **nothing else** — no lowercasing, no punctuation stripping.

Collisions within a chapter (identical repeated lines, which happen) get a `-2`, `-3` suffix by order of appearance.

### The tradeoff, stated plainly

This scheme is **stable under insertion and reordering** — adding a paragraph doesn't renumber everything after it — and **unstable under editing**. Edit a line's text and its ID changes, orphaning any override attached to it.

That is the right tradeoff here: reordering and insertion are constant (the author keeps journaling), whereas editing a line the author already corrected is rare, and when it happens the override *should* lapse — the text it was correcting no longer exists.

Orphans are reported as `W-ORPHAN-OVERRIDE` with the old text quoted, so the fix is obvious. `rpgj overrides prune` clears them.

Chapter IDs: `slug(frontmatter.title or filename)`, prefixed with `s{session:02d}_` when a session number exists. Scene IDs: `{chapter_id}__sc{NN:02d}`. All three must match `^[a-z][a-z0-9_]*$` after generation; generation failure is an error, not a silent mangle.

## 6. Overrides

`overrides.jsonl` — one JSON object per line, order-independent.

```jsonl
{"beat":"s04_drowned_chapel-a1b2c3d4","set":{"speaker_id":"kael"},"note":"LLM guessed Mira"}
{"beat":"s04_drowned_chapel-9f8e7d6c","set":{"render":"hidden"}}
{"scope":"character","id":"mira","set":{"color":"#ffd0d0"}}
```

- `beat` + `set` — patch a beat. Only whitelisted fields may be set: `text`, `raw`, `speaker_id`, `type`, `render`, `tone`, `question`, `answer`.
- `scope` + `id` + `set` — patch a character, location, scene, or chapter.
- Every field written by an override gets `provenance: "human"`, which makes it immune to the enrich stage.
- `note` is free text for the human, ignored by the pipeline.

Application order in `rpgj parse`: build IR → apply overrides → validate. An override that fails validation (e.g. `speaker_id` naming a nonexistent character) is a hard error with the offending line number.

`rpgj freeze` computes the diff between an edited `build/story.ir.json` and a clean re-parse, and appends the deltas. It must be idempotent: freeze, rebuild, freeze again → no new lines.

## 7. Determinism rules

The IR is compared byte-for-byte in tests, so:

- Serialise with `indent=2`, `sort_keys=True`, `ensure_ascii=False`, trailing newline.
- **No timestamps anywhere in the IR.** Not in `story`, not in `source`. A "generated at" field would break every golden test on every run. Build metadata that genuinely needs a clock goes to stderr or a separate `build/build-info.json`, never into the IR.
- No absolute paths. `source.file` is relative to the vault root, with forward slashes on every platform.
- Lists are in deterministic order: chapters by `order`, characters by `id`, beats by source position.

## 8. Validation

`rpgj lint` (and every stage on load) enforces:

| Check | Severity |
|---|---|
| `ir_version` major matches | error |
| All IDs match `^[a-z][a-z0-9_]*$` | error |
| `dialogue.speaker_id` resolves to a character | error |
| `scene.location` resolves to a location | error |
| `image.asset_id` appears in the manifest | error at render time |
| Beat IDs unique within the IR | error |
| No beat has empty text after stripping | warning (dropped from render) |
| `oracle.raw` non-empty | error |
| A chapter has ≥1 scene, a scene has ≥1 beat | warning |

## 9. Worked example

Input (`Sessions/04 Drowned Chapel.md`, lines 9–16):

```markdown
## Approaching the doors

> Oracle: Is the door barred? **Yes, and...** (roll 87)

Kael pressed a shoulder to the door.

"We're not getting through that," he said.
```

Output IR fragment:

```json
{
  "id": "s04_drowned_chapel__sc01",
  "title": "Approaching the doors",
  "location": "drowned_chapel",
  "mood": "tense",
  "cast": ["kael"],
  "beats": [
    {
      "id": "s04_drowned_chapel-3c1f90ab",
      "type": "oracle",
      "render": "aside",
      "raw": "Oracle: Is the door barred? **Yes, and...** (roll 87)",
      "question": "Is the door barred?",
      "answer": "Yes, and...",
      "roll": 87,
      "table": null,
      "source": { "file": "Sessions/04 Drowned Chapel.md", "line": 11 },
      "provenance": { "raw": "journal" },
      "tags": [], "links": []
    },
    {
      "id": "s04_drowned_chapel-77b20e14",
      "type": "narration",
      "render": "show",
      "text": "Kael pressed a shoulder to the door.",
      "source": { "file": "Sessions/04 Drowned Chapel.md", "line": 13 },
      "provenance": { "text": "journal" },
      "tags": [], "links": []
    },
    {
      "id": "s04_drowned_chapel-e4a5b6c7",
      "type": "dialogue",
      "render": "show",
      "text": "We're not getting through that,",
      "speaker_id": "kael",
      "attribution_hint": "he said.",
      "tone": null,
      "source": { "file": "Sessions/04 Drowned Chapel.md", "line": 15 },
      "provenance": { "text": "journal", "speaker_id": "llm" },
      "tags": [], "links": []
    }
  ]
}
```

Note `speaker_id` carries `provenance: "llm"` — the parser found no deterministic attribution (`he` is not an alias), so the enrich stage resolved it. Under `--no-llm` this beat would have `speaker_id: null` and render as narration. Hash values above are illustrative; the real ones come from the algorithm in §5.
