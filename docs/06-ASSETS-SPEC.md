# 06 — Assets & Placeholders Spec

Audience: WP-5.

Decision D3: v1 supports InvokeAI for image generation, and ships fallback placeholder art plus a manifest describing everything the story needs. The manifest is the handoff to whoever makes the real art later if AI art is not used.

---

## 1. The manifest — `build/assets.manifest.json`

```json
{
  "manifest_version": "1.0",
  "backgrounds": [
    {
      "id": "bg_drowned_chapel",
      "kind": "background",
      "name": "The Drowned Chapel",
      "prompt_hint": "flooded gothic chapel interior, waist-deep black water, dim green light",
      "used_in": ["s04_drowned_chapel__sc01", "s05_the_reliquary__sc02"],
      "usage_count": 2,
      "expected_path": "images/bg/bg_drowned_chapel.png",
      "placeholder_path": "images/placeholder/bg_drowned_chapel.png",
      "status": "placeholder",
      "size": [1920, 1080]
    }
  ],
  "sprites": [
    {
      "id": "kael",
      "kind": "sprite",
      "name": "Kael Ardan",
      "prompt_hint": "a sellsword with a debt he doesn't talk about",
      "used_in": ["s04_drowned_chapel__sc01"],
      "usage_count": 1,
      "expected_path": "images/sprite/kael.png",
      "placeholder_path": "images/placeholder/sprite_kael.png",
      "status": "final",
      "size": [700, 1200]
    }
  ],
  "inline_images": [
    {
      "id": "chapel_sketch",
      "kind": "inline",
      "source_path": "attachments/chapel-sketch.png",
      "used_in": ["s04_drowned_chapel__sc01"],
      "expected_path": "images/inline/chapel_sketch.png",
      "status": "present"
    }
  ]
}
```

`status` is computed at manifest time by checking the filesystem:

| Value | Meaning |
|---|---|
| `placeholder` | No real art. A generated placeholder is in use. |
| `final` | A file exists at `expected_path`. Real art. |
| `present` | Inline image copied from the vault. |
| `missing` | An inline image referenced by the journal that does not resolve. Also emits `W-MISSING-IMAGE`. |

Sort every list by `id`. Do not put a timestamp in the manifest — same determinism rule as the IR ([03-IR-SPEC §7](03-IR-SPEC.md#7-determinism-rules)).

`usage_count` and `used_in` exist so an artist can prioritise: the background used in eleven scenes is worth more effort than the one used once.

## 2. Placeholder generation

`rpgj assets --emit-placeholders` writes PNGs into `renpy/game/images/placeholder/`.

**Only for assets whose status is `placeholder`.** Never write into `images/bg/` or `images/sprite/` — those are artist territory, and an accidental overwrite there loses work that can't be regenerated. This is why placeholders live in their own directory rather than being written to the expected path.

### Background placeholder

- `assets.bg_size`, default 1920×1080.
- Flat fill, colour derived from `sha256(id)` → HSL with fixed low saturation (~0.25) and mid lightness (~0.35). Deterministic and stable.
- Centred text: the location `name`, then the `id` in a smaller monospace line beneath it.
- A thin border inset ~40px, so it reads as deliberate placeholder rather than a rendering failure.

### Sprite placeholder

- `assets.sprite_size`, default 700×1200, **RGBA with a transparent background** — an opaque sprite rectangle covering the background looks broken.
- A simple rounded silhouette in the character's `color` at ~70% opacity.
- Character `name` centred in the upper third.

### Inline images

Copied from the vault into `images/inline/{id}.png`, converted to PNG if needed. Not placeholdered — if the file is missing it is dropped from the render with a warning, since the author clearly intended a specific image.

### Determinism

Same input → byte-identical PNG. That means:

- No timestamps in PNG metadata. Pillow writes none by default; do not add any.
- Pin the font. Bundle a permissively-licensed font in `src/rpg_journal/assets/fonts/` rather than relying on a system font, which differs across machines and would break golden tests.
- Fixed Pillow save parameters (`optimize=False`, default compression).

Golden tests compare placeholder PNGs by hash, so a font substitution would fail CI on someone else's laptop. Bundling the font is not optional.

## 3. Reporting

`rpgj assets` prints a summary:

```
Assets: 12 backgrounds (2 final, 10 placeholder)
         5 sprites     (1 final,  4 placeholder)
         3 inline      (3 present)

Highest-impact missing art:
  bg_drowned_chapel   11 scenes
  bg_the_road          6 scenes
  kael                 9 scenes
```

That ranking is the actual product of this work package. The placeholders make the game runnable; the ranked list makes the art commissionable.

## 4. Handoff to real art

Documented in `README.md` for the eventual artist:

1. Read `build/assets.manifest.json`.
2. Make a file at `expected_path` — matching `size` is recommended, not required; Ren'Py scales.
3. Rebuild. The renderer's resolution order ([04-RENPY-OUTPUT-SPEC §5](04-RENPY-OUTPUT-SPEC.md#5-images--01_imagesrpy)) picks the real file up automatically and flips `status` to `final`.

No code change, no config change, no manifest edit. Drop the file into `images/bg/` or `images/sprite/` and rebuild.

> [!IMPORTANT]
> **Directory Placement Rule**: Real/updated image assets MUST be placed in `images/bg/` (for backgrounds) or `images/sprite/` (for character portraits/sprites). Do NOT place real art into `images/placeholder/` — files in `images/placeholder/` are transient placeholders generated by `rpgj` and will be overwritten during build steps when an asset's status is `placeholder`.

## 5. Bill of Materials (BOM) & AI Generation Spec

### 5.1 Specifications & Dimensions

| Asset Kind | Dimensions | Format | Transparency | Description |
|---|---|---|---|---|
| Background (`bg`) | 1920 × 1080 (16:9) | PNG / JPG | Opaque (RGB) | Scene background image. Expected path: `images/bg/{bg_id}.png` |
| Sprite (`sprite`) | 700 × 1200 | PNG | Transparent (RGBA) | Character portrait / silhouette. Must be transparent background. Expected path: `images/sprite/{sprite_id}.png` |
| Inline (`inline`) | Variable | PNG / JPG | RGB / RGBA | Embedded vault graphics and props. Expected path: `images/inline/{inline_id}.png` |

### 5.2 Fixture BOM: Fate Accelerated (`tests/fixtures/vaults/fate-accelerated`)

#### Backgrounds (`images/bg/`)

| Asset ID | Location Name | Expected Path | Prompt Hint for InvokeAI |
|---|---|---|---|
| `bg_afterlife_lounge` | Afterlife Lounge | `images/bg/bg_afterlife_lounge.png` | `cyberpunk underground lounge bar, dim cracked neon lights, rain outside window, leather booths, synth-whiskey glasses, dark atmospheric sci-fi, digital art` |
| `bg_aethercorp_perimeter` | AetherCorp Perimeter | `images/bg/bg_aethercorp_perimeter.png` | `dark cyberpunk narrow alleyway behind massive high-tech skyscraper, heavy metal blast doors, exhaust vents with green light reflection, rainy night, digital art` |
| `bg_aethercorp_vault` | AetherCorp Data Vault | `images/bg/bg_aethercorp_vault.png` | `high-tech server room interior, glowing azure liquid cooling tubes, glowing holographic main terminal, dark futuristic server racks, digital art` |

#### Sprites (`images/sprite/`)

| Asset ID | Character Name | Expected Path | Prompt Hint for InvokeAI |
|---|---|---|---|
| `val` | Valeria "Val" Vane | `images/sprite/val.png` | `cyberpunk female netrunner hacker, wearing visor, futuristic jacket, sidearm holster, glowing blue cybernetic accents, full body portrait, isolated on transparent background, digital art` |
| `jax` | Jax Sterling | `images/sprite/jax.png` | `smooth cyberpunk male fixer, stylish futuristic coat, amber glowing ocular implant, confident expression, full body portrait, isolated on transparent background, digital art` |

### 5.3 Fixture BOM: Drowned Chapel (`tests/fixtures/vaults/drowned-chapel`)

#### Backgrounds (`images/bg/`)

| Asset ID | Location Name | Expected Path | Prompt Hint for InvokeAI |
|---|---|---|---|
| `bg_drowned_chapel` | The Drowned Chapel | `images/bg/bg_drowned_chapel.png` | `flooded gothic chapel interior, waist-deep black water, floating wooden pews, dim green light, dark fantasy, digital painting` |
| `bg_the_nave` | The Chapel Nave | `images/bg/bg_the_nave.png` | `dark ancient stone chapel nave, flickering taper candles, long eerie shadows, flooded stone floor, dark fantasy` |
| `bg_undercroft` | Undercroft / Reliquary | `images/bg/bg_undercroft.png` | `subterranean reliquary vault under ruined chapel, ancient rusted iron cages, murky green water, eerie glowing runes, dark fantasy` |
| `bg_the_reliquary` | The Reliquary | `images/bg/bg_the_reliquary.png` | `subterranean reliquary vault under ruined chapel, ancient rusted iron cages, murky green water, eerie glowing runes, dark fantasy` |

#### Sprites (`images/sprite/`)

| Asset ID | Character Name | Expected Path | Prompt Hint for InvokeAI |
|---|---|---|---|
| `kael` | Kael Ardan | `images/sprite/kael.png` | `weathered dark fantasy sellsword mercenary, worn leather and plate armor, broadsword, stoic expression, full body portrait, isolated on transparent background` |
| `mira` | Mira | `images/sprite/mira.png` | `young dark fantasy scholar mystic, holding a brass lantern, robes, cautious look, full body portrait, isolated on transparent background` |


