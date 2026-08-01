# 02 — Journal Format (Input Contract)

Audience: WP-2 (parser). Everyone else can skim §1 and §7.

## 1. Principle: the journal is not a config file

The author writes for themselves while playing. The parser adapts to them, not the reverse. So:

- **Nothing is mandatory.** A vault of bare `.md` files with no frontmatter must parse.
- **Unrecognised syntax is prose, not an error.** If the parser doesn't understand a block, it becomes narration. It never drops content silently and never crashes on it.
- **Conventions are opt-in affordances.** Using them gives better output. Not using them gives acceptable output.

A parse that produces a playable-but-imperfect story beats a parse that refuses to run.

## 2. Vault discovery

- Recursively glob `**/*.md` under the vault root.
- Skip anything matching `parse.exclude` (default: `templates/**`, `.obsidian/**`, `**/README.md`).
- Skip files whose frontmatter has `rpgj: ignore`.
- Files under a directory named `Characters/`, `NPCs/`, or `Cast/` are **cast files**, not chapters (§6).
- Everything else is a chapter file.

### Chapter ordering

With `parse.order = "frontmatter"` (default), sort by, in order of preference:

1. `order:` (number) in frontmatter
2. `session:` (number) in frontmatter
3. `date:` (ISO date) in frontmatter
4. Natural sort of the path (`Session 2` before `Session 10`)

Ordering must be **total and stable** — ties break on path. Two chapters must never swap between runs.

## 3. Chapter file anatomy

```markdown
---
session: 4
date: 2026-03-14
title: The Drowned Chapel
location: drowned-chapel
tags: [kael, reliquary]
---

# Session 4 — The Drowned Chapel

## Approaching the doors

> Oracle: Is the door barred? **Yes, and...** (roll 87)

Kael pressed a shoulder to the door. It gave a finger's width and stopped,
water sluicing through the gap.

"We're not getting through that," he said.

*Something moved behind it. Something that had been waiting.*

- [ ] Vow: find the reliquary (dangerous)

(OOC: I want this to be the turning point of the arc.)

![[chapel-sketch.png]]
```

### Frontmatter keys the parser reads

| Key | Type | Maps to |
|---|---|---|
| `title` | string | `chapter.title` |
| `session` / `order` | number | chapter ordering |
| `date` | ISO date | chapter ordering, `chapter.date` |
| `location` | string | default location for the chapter's first scene |
| `mood` | string | default mood |
| `cast` | list of strings | pre-seeds the chapter's cast |
| `rpgj` | `ignore` | skip this file |

Unknown keys are preserved verbatim into `chapter.frontmatter` and otherwise ignored. Never error on an unknown key.

## 4. Block classification

The parser walks the Markdown as a flat sequence of **blocks** (paragraph, heading, blockquote, list item, image, code fence, thematic break) and assigns each a beat type.

Classification order — **first match wins**:

| # | Rule | Beat type | Default render |
|---|---|---|---|
| 1 | Config `parse.rules.mechanic` patterns (user-supplied, D4) | as configured | as configured |
| 2 | Heading `#` | chapter title (consumed, not a beat) | — |
| 3 | Heading `##`/`###` | **scene boundary**, heading text becomes `scene.title` | — |
| 4 | Blockquote starting `> Oracle:` / `> Ask:` / `> Q:` | `oracle` | `aside` |
| 5 | Any other blockquote | `oracle` if it contains a yes/no+roll shape, else `narration` | `aside` / `show` |
| 6 | Task list item `- [ ]` / `- [x]` | `mechanic` | `hidden` |
| 7 | Paragraph starting `(OOC` or `//` | `meta` | `hidden` |
| 8 | Paragraph wholly wrapped in `*…*` or `_…_` | `thought` | `show` |
| 9 | Paragraph containing a quoted span `"…"` | `dialogue` (see §5) | `show` |
| 10 | Image `![[x.png]]` or `![](x.png)` | `image` | `show` |
| 11 | Code fence | `meta` | `hidden` |
| 12 | Thematic break `---` | scene boundary | — |
| 13 | Anything else | `narration` | `show` |

Rule 1 running first is what makes the pipeline system-agnostic: an Ironsworn player adds a `Strong Hit|Weak Hit|Miss` pattern; a Mythic player adds a Fate Chart pattern. Neither is hardcoded.

### Oracle parsing

When a block classifies as `oracle`, try to pull structure out of it — but degrade gracefully:

```
> Oracle: Is the door barred? **Yes, and...** (roll 87)
          ^^^^^^^^^^^^^^^^^^^  ^^^^^^^^^^^^   ^^
          question             answer         roll
```

Heuristics: text before the first `?` is the question; a bolded span or the text after `?` is the answer; a bare integer in parentheses or after `roll` is the roll. **Any part that can't be extracted is left null, and `raw` always holds the original text.** The renderer falls back to `raw` when the structured fields are missing, so a failed extraction costs formatting, never content.

## 5. Dialogue

A paragraph containing a `"…"` span becomes a `dialogue` beat. The parser splits it into:

- `text` — the quoted content, quotes stripped
- `attribution_hint` — the surrounding narrative text (`he said`, `Kael muttered`) with the quote removed
- `speaker_id` — resolved deterministically if possible, else `null`

Deterministic resolution, in order:

1. A screenplay-style prefix: `Kael: "We're not getting through that."` → `kael`.
2. A known cast name or alias appearing in the attribution hint → that character.
3. Otherwise `null`, and the enrich stage's `attribute` task fills it in (see [05-ENRICHMENT-SPEC](05-ENRICHMENT-SPEC.md)).

With `--no-llm` and no resolution, an unattributed line renders as narration with the quotes intact — correct, just less pretty.

Multiple quoted spans in one paragraph split into multiple beats, preserving order, with any interleaved narrative becoming its own `narration` beat.

Straight `"` and curly `“ ”` quotes both count. So do `'…'` spans **only** when the paragraph contains no `"` spans — otherwise apostrophes cause chaos.

## 6. Cast files

A file under `Characters/` describes one character.

```markdown
---
id: kael
name: Kael Ardan
aliases: [Kael, K., the sellsword]
color: "#c8ffc8"
portrait: kael
---

A sellsword with a debt he doesn't talk about.
```

`id` defaults to a slug of the filename. `name` defaults to the filename. `aliases` feed dialogue attribution. `color` is the Ren'Py speaker-name colour; if absent, one is derived deterministically from a hash of the `id` so it is stable across runs.

Characters mentioned in the journal but with no cast file are auto-created from the name the LLM or the parser saw, with `provenance: "llm"` or `"journal"`, and reported so the author can add a proper file.

## 7. Wikilinks, embeds, and other Obsidian syntax

| Syntax | Handling |
|---|---|
| `[[Note]]` | Replaced with `Note` in prose. Recorded in `beat.links`. |
| `[[Note\|display]]` | Replaced with `display`. |
| `![[image.png]]` | An `image` beat; the file is resolved against the vault and registered as an asset. |
| `![[Other Note]]` | Not inlined. Becomes a `meta` beat (hidden). Transclusion is out of scope. |
| `#tag` | Stripped from prose, collected into `beat.tags`. |
| `%%comment%%` | Removed entirely. |
| `> [!note] Title` (callout) | The callout type becomes a tag; body is classified normally. |
| `==highlight==` | Unwrapped to plain text. |
| `**bold**`, `*italic*` | **Preserved** and converted to Ren'Py text tags at render time (`{b}`, `{i}`). See [04-RENPY-OUTPUT-SPEC §4](04-RENPY-OUTPUT-SPEC.md#4-string-escaping). |
| Footnotes `[^1]` | Reference stripped; footnote body becomes a `meta` beat. |
| HTML tags | Stripped, contents kept. |

## 8. Parser diagnostics

The parser emits structured diagnostics rather than exceptions for content problems. Each carries `file`, `line`, `severity`, `code`, `message`.

| Code | Severity | Meaning |
|---|---|---|
| `E-FRONTMATTER` | error | Malformed YAML. File skipped, build continues. |
| `E-DUPLICATE-ID` | error | Two chapters resolve to the same ID. |
| `W-NO-CAST` | warning | Dialogue attributed to an unknown name. |
| `W-MISSING-IMAGE` | warning | `![[x.png]]` does not resolve to a file. |
| `W-ORPHAN-OVERRIDE` | warning | An override's beat ID no longer exists. |
| `W-EMPTY-CHAPTER` | warning | A chapter produced zero beats. |
| `I-RULE-MATCH` | info | Which config rule matched which block (`-v` only). |

Errors fail the build (exit 1) unless `--keep-going`. Warnings never do. Every diagnostic must name a real file and line, because the whole point is that the author can go fix their journal.

## 9. Reference fixture

`tests/fixtures/vaults/drowned-chapel/` is the canonical input. Its expected IR is `tests/golden/drowned-chapel.ir.json`. Any parser change that alters that golden file must be a deliberate, reviewed change — see [07-TESTING-AND-CI](07-TESTING-AND-CI.md).
