# Replay UI audit

This audit records the layout and runtime gaps found in the Ren'Py replay shell on
2026-08-13. It is intentionally actionable: each item names the visible failure,
its cause, and the implemented acceptance condition.

| Gap | User impact | Fix and acceptance condition |
|---|---|---|
| Inline images were emitted without declarations | Ren'Py lint failed on journal image beats such as `cyber_key` | Declare an inline image only when `images/inline/{id}` exists; otherwise omit the beat. Lint must report no undefined image. |
| Scene jumps did not update replay state | Chapter highlighting became stale after jumping directly to a scene | Every scene label updates both `current_chapter_id` and `current_scene_id`. |
| Every scene reset the stage | Identical backgrounds re-dissolved and sprites flashed between adjacent scenes | Adjacent scenes retain an unchanged background and only apply cast/position deltas; non-linear scene jumps rebuild the complete stage. |
| Mechanics used narration styling | Oracle and rules asides were visually inconsistent with explicit oracle beats | All aside groups use `c_oracle`, preserving the dedicated font, colour, and size. |
| Configured mechanics default was ignored | `show_mechanics_default = false` still started with mechanics visible | Generate `rpgj_show_mechanics_default` and apply it only when the persistent preference has never been set. |
| Main menu assumed one fixture's artwork | Other stories displayed the Drowned Chapel background or failed when it was absent | Derive the menu background from the first rendered scene and use the declared Ren'Py image name; use the neutral fill for an empty story. |
| Empty chapter selection had no explanation | A legal empty vault produced a blank selector | Show an explicit “No chapters are available yet” state. |
| UI changes lacked regression checks | Layout contracts could drift while Python tests stayed green | Renderer tests now cover scene state, stage deltas, inline-image handling, menu metadata, mechanics styling, and configured defaults; Ren'Py lint remains the runtime gate. |

## Remaining manual checks

After changing fonts, art, or resolution, play the fixture once at 1920×1080 and
at a smaller 16:9 window. Check long chapter titles, wrapped scene buttons,
history rows, keyboard mechanics toggling, and direct jumps both forward and
backward. These are visual checks and should supplement, not replace, lint.
