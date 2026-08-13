"""Asset manifest generation and status tracking.

Follows Section 1 of 06-ASSETS-SPEC.md.
"""

from pathlib import Path
from typing import Any

from rpg_journal.config import Config
from rpg_journal.errors import DiagnosticCollector
from rpg_journal.ir.models import IR, ImageBeat


def generate_asset_manifest(
    ir: IR,
    game_dir: Path,
    config: Config,
    collector: DiagnosticCollector | None = None,
) -> dict[str, Any]:
    """Generate deterministic asset manifest dict for IR against game_dir."""
    bg_usage: dict[str, set[str]] = {}
    sprite_usage: dict[str, set[str]] = {}
    inline_usage: dict[str, set[str]] = {}

    for ch in ir.chapters:
        for sc in ch.scenes:
            loc_obj = next((loc for loc in ir.locations if loc.id == sc.location), None)
            bg_id = loc_obj.background if loc_obj else f"bg_{sc.location}"
            if bg_id:
                bg_usage.setdefault(bg_id, set()).add(sc.id)

            for char_id in sc.cast:
                sprite_usage.setdefault(char_id, set()).add(sc.id)

            for beat in sc.beats:
                if isinstance(beat, ImageBeat):
                    inline_usage.setdefault(beat.asset_id, set()).add(sc.id)

    # Build backgrounds manifest list
    bg_items = []
    for loc in ir.locations:
        bg_id = loc.background or f"bg_{loc.id}"
        expected_rel = f"images/bg/{bg_id}.png"
        placeholder_rel = f"images/placeholder/{bg_id}.png"

        expected_full = game_dir / expected_rel
        status = "final" if expected_full.exists() else "placeholder"

        used_in = sorted(bg_usage.get(bg_id, set()))
        bg_items.append(
            {
                "id": bg_id,
                "kind": "background",
                "name": loc.name,
                "prompt_hint": loc.prompt_hint,
                "used_in": used_in,
                "usage_count": len(used_in),
                "expected_path": expected_rel,
                "placeholder_path": placeholder_rel,
                "status": status,
                "size": list(config.assets.bg_size),
            }
        )

    # Build sprites manifest list
    sprite_items = []
    for char in ir.characters:
        if not char.portrait:
            continue
        sprite_id = char.portrait
        expected_rel = f"images/sprite/{sprite_id}.png"
        placeholder_rel = f"images/placeholder/sprite_{sprite_id}.png"

        expected_full = game_dir / expected_rel
        status = "final" if expected_full.exists() else "placeholder"

        used_in = sorted(sprite_usage.get(char.id, set()))
        sprite_items.append(
            {
                "id": sprite_id,
                "kind": "sprite",
                "name": char.name,
                "prompt_hint": char.description,
                "used_in": used_in,
                "usage_count": len(used_in),
                "expected_path": expected_rel,
                "placeholder_path": placeholder_rel,
                "status": status,
                "size": list(config.assets.sprite_size),
            }
        )

    # Sort manifest entries deterministically by id
    bg_items.sort(key=lambda x: x["id"])
    sprite_items.sort(key=lambda x: x["id"])

    manifest = {
        "manifest_version": "1.0",
        "backgrounds": bg_items,
        "sprites": sprite_items,
        "inline_images": [],
    }
    return manifest
