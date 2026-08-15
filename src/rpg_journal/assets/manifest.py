"""Asset manifest generation and status tracking.

Follows Section 1 of 06-ASSETS-SPEC.md.
"""

from pathlib import Path
from typing import Any

from rpg_journal.config import Config
from rpg_journal.errors import DiagnosticCollector
from rpg_journal.ir.models import IR, ImageBeat


def find_real_art_path(game_dir: Path, sub_dir: str, asset_id: str) -> str | None:
    """Check if real art exists under images/{sub_dir}/{asset_id}.{ext} (png, jpg, jpeg, webp)."""
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        rel_path = f"images/{sub_dir}/{asset_id}{ext}"
        if (game_dir / rel_path).exists():
            return rel_path
    return None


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
        real_path = find_real_art_path(game_dir, "bg", bg_id)
        expected_rel = real_path or f"images/bg/{bg_id}.png"
        placeholder_rel = f"images/placeholder/{bg_id}.png"

        status = "final" if real_path else "placeholder"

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
        real_path = find_real_art_path(game_dir, "sprite", sprite_id)
        expected_rel = real_path or f"images/sprite/{sprite_id}.png"
        placeholder_rel = f"images/placeholder/sprite_{sprite_id}.png"

        status = "final" if real_path else "placeholder"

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

    # Build inline images manifest list
    inline_items = []
    seen_inline = set()
    for ch in ir.chapters:
        for sc in ch.scenes:
            for beat in sc.beats:
                if isinstance(beat, ImageBeat) and beat.asset_id not in seen_inline:
                    seen_inline.add(beat.asset_id)
                    real_path = find_real_art_path(game_dir, "inline", beat.asset_id)
                    expected_rel = real_path or f"images/inline/{beat.asset_id}.png"
                    status = "present" if real_path else "missing"

                    if status == "missing" and collector:
                        file_loc = f"{beat.source.file}:{beat.source.line or 1}"
                        collector.warning(
                            "W-MISSING-IMAGE",
                            f"Inline image '{beat.asset_id}' ({file_loc}) not found",
                        )

                    used_in = sorted(inline_usage.get(beat.asset_id, set()))
                    inline_items.append(
                        {
                            "id": beat.asset_id,
                            "kind": "inline",
                            "source_path": beat.source_path,
                            "used_in": used_in,
                            "usage_count": len(used_in),
                            "expected_path": expected_rel,
                            "status": status,
                        }
                    )

    # Sort manifest entries deterministically by id
    bg_items.sort(key=lambda x: x["id"])
    sprite_items.sort(key=lambda x: x["id"])
    inline_items.sort(key=lambda x: x["id"])

    manifest = {
        "manifest_version": "1.0",
        "backgrounds": bg_items,
        "sprites": sprite_items,
        "inline_images": inline_items,
    }
    return manifest


def copy_inline_images(
    ir: IR,
    vault_dir: Path,
    game_dir: Path,
    collector: DiagnosticCollector | None = None,
) -> list[Path]:
    """Copy and format-convert inline images from vault attachments into images/inline/."""
    from PIL import Image

    inline_dir = game_dir / "images" / "inline"
    copied: list[Path] = []

    for ch in ir.chapters:
        for sc in ch.scenes:
            for beat in sc.beats:
                if not isinstance(beat, ImageBeat):
                    continue

                # Candidate source paths in vault
                candidates = [
                    vault_dir / beat.source_path,
                    vault_dir / "attachments" / Path(beat.source_path).name,
                    vault_dir / Path(beat.source_path).name,
                ]
                src_file = next((p for p in candidates if p.exists() and p.is_file()), None)

                if src_file:
                    dest_file = inline_dir / f"{beat.asset_id}.png"
                    dest_file.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        with Image.open(src_file) as img:
                            img.save(dest_file, format="PNG")
                        copied.append(dest_file)
                    except Exception as err:
                        if collector:
                            collector.warning(
                                "W-IMAGE-CONVERSION",
                                f"Failed to convert inline '{src_file}' -> '{dest_file}': {err}",
                            )
                elif collector:
                    file_loc = f"{beat.source.file}:{beat.source.line or 1}"
                    collector.warning(
                        "W-MISSING-IMAGE",
                        f"Inline image '{beat.asset_id}' ({file_loc}) not found in vault",
                    )

    return copied


def format_asset_summary(manifest: dict[str, Any]) -> str:
    """Format human-readable asset manifest summary and impact ranking per 06-ASSETS-SPEC.md §3."""
    bgs = manifest.get("backgrounds", [])
    sprites = manifest.get("sprites", [])
    inlines = manifest.get("inline_images", [])

    bg_final = sum(1 for b in bgs if b.get("status") == "final")
    bg_ph = sum(1 for b in bgs if b.get("status") == "placeholder")

    sp_final = sum(1 for s in sprites if s.get("status") == "final")
    sp_ph = sum(1 for s in sprites if s.get("status") == "placeholder")

    inl_present = sum(1 for i in inlines if i.get("status") == "present")
    inl_missing = sum(1 for i in inlines if i.get("status") == "missing")

    lines = [
        f"Assets: {len(bgs):2d} backgrounds ({bg_final} final, {bg_ph} placeholder)",
        f"        {len(sprites):2d} sprites     ({sp_final} final, {sp_ph} placeholder)",
    ]
    if inl_missing > 0:
        lines.append(
            f"        {len(inlines):2d} inline      ({inl_present} present, {inl_missing} missing)"
        )
    else:
        lines.append(f"        {len(inlines):2d} inline      ({inl_present} present)")

    missing_items = []
    for b in bgs:
        if b.get("status") == "placeholder":
            missing_items.append((b["id"], b.get("usage_count", 0)))
    for s in sprites:
        if s.get("status") == "placeholder":
            missing_items.append((s["id"], s.get("usage_count", 0)))
    for i in inlines:
        if i.get("status") == "missing":
            missing_items.append((i["id"], i.get("usage_count", 0)))

    # Sort by usage_count descending, id ascending
    missing_items.sort(key=lambda x: (-x[1], x[0]))

    if missing_items:
        lines.append("")
        lines.append("Highest-impact missing art:")
        for asset_id, count in missing_items:
            scene_word = "scene" if count == 1 else "scenes"
            lines.append(f"  {asset_id:<20} {count:2d} {scene_word}")

    return "\n".join(lines)
