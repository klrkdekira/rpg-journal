# 00 — Project Brief

**Project:** `rpg-journal` — convert a solo-play tabletop RPG journal into a Ren'Py visual novel that *replays* the story.

**Status:** Design complete, implementation not started. This document set is the handoff.

---

## 1. What we are building

A command-line pipeline, `rpgj`, that takes an Obsidian-style Markdown journal of solo RPG sessions and produces a runnable Ren'Py project which plays the story back as a visual novel.

```
journal vault (.md)  →  rpgj  →  renpy/ project  →  a game you click through
```

The output is a **reading experience**, not a game. There is no dice, no oracle, no character sheet, no branching. The player advances text, and optionally jumps to a chapter.

## 2. Why the pipeline exists (rather than hand-writing the script)

A solo journal is written for one reader — the person who played it. It is full of mechanical noise (oracle rolls, move outcomes, progress ticks), shorthand, and out-of-character asides. Reading it back a year later is a chore. Hand-converting 40 sessions into a Ren'Py script is worse.

The pipeline does three things a human would otherwise do by hand:

1. **Separate story from mechanics.** Prose stays; dice results become optional asides.
2. **Attribute dialogue.** Turn `"We're not getting through that," he said.` into a Ren'Py line spoken by the `kael` character.
3. **Structure it.** Sessions become chapters, chapters become scenes, scenes get a background and a cast.

## 3. Locked decisions

These were decided with the project owner before design. Do not relitigate them; if you believe one is wrong, raise it and keep building.

| # | Decision | Consequence |
|---|---|---|
| D1 | **Input is Markdown / an Obsidian vault** | Parser must tolerate freeform structure, YAML frontmatter, `[[wikilinks]]`, callouts, and task lines. No schema is imposed on the author. |
| D2 | **Hybrid conversion: deterministic rules + optional LLM, over a reviewable IR** | A JSON intermediate representation sits between parsing and rendering. It is human-readable, human-editable, and diffable. The LLM stage is optional and cached. |
| D3 | **Placeholders & AI Art for v1** | Use InvokeAI for image generation. Fallback to solid-colour labelled placeholders and emit an asset manifest if AI generation fails, so art can be dropped in later. |
| D4 | **System-agnostic** | No Ironsworn/Mythic/etc. assumptions baked in. Mechanical lines are detected by generic heuristics plus user-supplied regex rules in config. |

## 4. Scope

### In scope (v1)

- Parse a Markdown vault into a validated IR.
- Classify each block as narration, dialogue, thought, oracle, mechanic, meta, or image.
- Optional LLM enrichment: speaker attribution, prose polish, scene metadata, cast extraction.
- Human overrides that survive re-runs of the pipeline.
- Render a Ren'Py project: characters, chapters, scenes, images, and a runtime shell.
- Placeholder image generation + an asset manifest.
- AI image generation using an InvokeAI endpoint.
- Voice generation using remote TTS services.
- A chapter/scene select screen, autoplay, and a toggle that shows or hides the mechanical asides.
- `renpy lint` clean output, verified in CI.

### Out of scope (v1) — do not build these

- Player choices, branching, or any gameplay. This is replay only.
- Real artwork, music.
- A GUI editor for the IR. The IR is edited in a text editor.
- Live sync / file watching. The pipeline is run manually.
- Distribution builds (`renpy distribute`), itch.io packaging, web export.
- Support for non-Markdown journal formats.

## 5. Success criteria

The project is done when, from a clean checkout:

1. `rpgj build tests/fixtures/vaults/drowned-chapel` produces a Ren'Py project.
2. That project passes `renpy.sh renpy/ lint --error-code`.
3. Launching it plays the sample session start-to-finish with placeholder art.
4. Toggling "show mechanics" in-game reveals the oracle asides and hides them again.
5. Editing a line in `build/story.ir.json`, running `rpgj freeze`, and rebuilding preserves that edit.
6. `rpgj build --no-llm` produces byte-identical output to a cached LLM build for the fixture vault.
7. `pytest` is green and golden-file tests cover parse → IR → `.rpy`.

## 6. Glossary

| Term | Meaning |
|---|---|
| **Vault** | The input directory of Markdown files. Obsidian's term; we use it generically. |
| **Session** | One journal file. Usually maps to one **chapter**. |
| **Chapter** | A top-level unit of the story. One Ren'Py label, one generated `.rpy` file. |
| **Scene** | A run of beats sharing a location and mood. Drives `scene bg_x`. |
| **Beat** | The atomic unit of the IR — one line of narration, one line of dialogue, one oracle result. Maps to roughly one Ren'Py statement. |
| **IR** | Intermediate Representation. `build/story.ir.json`. The contract between all pipeline stages. See [03-IR-SPEC](03-IR-SPEC.md). |
| **Override** | A human correction to a beat, stored in `overrides.jsonl`, reapplied on every build. |
| **Aside** | A beat that is shown only when the player has mechanics display turned on. |
| **Provenance** | Per-field record of where a value came from: `journal`, `llm`, or `human`. |
| **Machine-owned** | A file the renderer deletes and rewrites. Never hand-edit. |
| **Shell** | The hand-written Ren'Py code (GUI, screens, options) that generated code plugs into. |

## 7. Document map

Read in this order.

| Doc | Read if you are… |
|---|---|
| [01-ARCHITECTURE](01-ARCHITECTURE.md) | anyone. Pipeline, repo layout, CLI, file ownership. |
| [02-JOURNAL-FORMAT](02-JOURNAL-FORMAT.md) | building the parser (WP-2). The input contract. |
| [03-IR-SPEC](03-IR-SPEC.md) | **everyone.** This is the contract between every stage. |
| [04-RENPY-OUTPUT-SPEC](04-RENPY-OUTPUT-SPEC.md) | building the renderer (WP-4) or the shell (WP-6). |
| [05-ENRICHMENT-SPEC](05-ENRICHMENT-SPEC.md) | building the LLM stage (WP-3). |
| [06-ASSETS-SPEC](06-ASSETS-SPEC.md) | building placeholders/manifest (WP-5). |
| [07-TESTING-AND-CI](07-TESTING-AND-CI.md) | anyone writing code. |
| [08-WORK-PACKAGES](08-WORK-PACKAGES.md) | **your task assignment lives here.** |
| [09-CONVENTIONS](09-CONVENTIONS.md) | anyone writing code. Rules of engagement for parallel agents. |
