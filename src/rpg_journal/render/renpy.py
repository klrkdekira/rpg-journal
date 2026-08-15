"""Ren'Py project rendering orchestrator.

Generates .rpy files under game/generated/ from IR model.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jinja2

from rpg_journal.config import Config
from rpg_journal.ir.models import IR, ImageBeat
from rpg_journal.render.escape import escape_renpy_string

ATTRIBUTION_PATTERNS = [
    re.compile(r"^(he|she|they|it)\s+said\.?$", re.IGNORECASE),
    re.compile(r"^said\s+\w+\.?$", re.IGNORECASE),
]


def is_orphaned_attribution(text: str, character_names: set[str]) -> bool:
    text = text.strip()
    if not text:
        return False
    # Bare speaker label: "Name:"
    if text.endswith(":") and text[:-1].strip().lower() in character_names:
        return True
    for pat in ATTRIBUTION_PATTERNS:
        if pat.match(text):
            return True
    # "said Name." or "Name said."
    words = text.rstrip(".").split()
    if len(words) == 2:
        if words[0].lower() == "said" and words[1].lower() in character_names:
            return True
        if words[1].lower() == "said" and words[0].lower() in character_names:
            return True
    return False


TEMPLATES_DIR = Path(__file__).parent / "templates"


@dataclass
class RenderedBeatGroup:
    is_aside: bool
    beats: list[dict[str, Any]]


def resolve_image_path(game_dir: Path, sub_dir: str, asset_id: str, placeholder_rel: str) -> str:
    """Real art at images/{sub_dir}/{asset_id}.{ext} wins; else fall back to placeholder.

    Mirrors the status check in assets/manifest.py so declarations always point
    at a file that actually exists on disk (04-RENPY-OUTPUT-SPEC §5).
    """
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        rel_path = f"images/{sub_dir}/{asset_id}{ext}"
        if (game_dir / rel_path).exists():
            return rel_path
    return placeholder_rel


def find_image_path(game_dir: Path, sub_dir: str, asset_id: str) -> str | None:
    """Return an existing image path, accepting all formats supported by the renderer."""
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        rel_path = f"images/{sub_dir}/{asset_id}{ext}"
        if (game_dir / rel_path).exists():
            return rel_path
    return None


def safe_write_text(file_path: Path, base_dir: Path, text: str) -> None:
    """Safely write text to file, asserting path safety against base_dir."""
    resolved = file_path.resolve()
    resolved_base = base_dir.resolve()
    if not resolved.is_relative_to(resolved_base):
        raise ValueError(
            f"Path safety violation: '{file_path}' is outside base directory '{base_dir}'"
        )
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(text, encoding="utf-8")


def group_scene_beats(
    beats: list[Any], mode: str = "adv", nvl_run_length: int = 4
) -> list[RenderedBeatGroup]:
    """Group consecutive aside beats into single block structures and annotate NVL runs."""
    groups: list[RenderedBeatGroup] = []
    curr_aside = False
    curr_beats: list[dict[str, Any]] = []

    for b in beats:
        b_dict = b.model_dump(mode="json")
        b_render = b_dict.get("render", "show")
        is_aside = b_render == "aside"

        # Text to escape
        raw_text = getattr(b, "text", None) or getattr(b, "raw", None) or ""
        b_dict["text_escaped"] = escape_renpy_string(raw_text)
        b_dict["is_nvl"] = False
        b_dict["nvl_clear_before"] = False
        b_dict["nvl_clear_after"] = False

        if not curr_beats:
            curr_aside = is_aside
            curr_beats.append(b_dict)
        elif is_aside == curr_aside:
            curr_beats.append(b_dict)
        else:
            groups.append(RenderedBeatGroup(is_aside=curr_aside, beats=curr_beats))
            curr_aside = is_aside
            curr_beats = [b_dict]

    if curr_beats:
        groups.append(RenderedBeatGroup(is_aside=curr_aside, beats=curr_beats))

    # Annotate NVL runs on non-aside groups
    for group in groups:
        if group.is_aside:
            continue

        n_beats = len(group.beats)
        i = 0
        while i < n_beats:
            # Find contiguous narration run
            if (
                group.beats[i].get("type") == "narration"
                and group.beats[i].get("render") != "hidden"
            ):
                start_idx = i
                while (
                    i < n_beats
                    and group.beats[i].get("type") == "narration"
                    and group.beats[i].get("render") != "hidden"
                ):
                    i += 1
                end_idx = i - 1
                run_length = end_idx - start_idx + 1

                if mode == "nvl" or run_length >= nvl_run_length:
                    for k in range(start_idx, end_idx + 1):
                        group.beats[k]["is_nvl"] = True
                    group.beats[start_idx]["nvl_clear_before"] = True
                    group.beats[end_idx]["nvl_clear_after"] = True
            else:
                i += 1

    return groups


def render_renpy_project(ir: IR, game_dir: Path, config: Config | None = None) -> Path:
    """Render full IR to Ren'Py .rpy files under game_dir/generated/."""
    generated_dir = game_dir / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)

    # Wipe previous output: generated/ is fully owned by this renderer, so stale
    # files from a prior render (e.g. a different vault's chapters) must not survive.
    resolved_generated = generated_dir.resolve()
    for stale_path in generated_dir.iterdir():
        if not stale_path.resolve().is_relative_to(resolved_generated):
            raise ValueError(f"Path safety violation: '{stale_path}' is outside '{generated_dir}'")
        stale_path.unlink()

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATES_DIR),
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    # 1. 00_characters.rpy
    chars_data = []
    for c in ir.characters:
        c_dict = c.model_dump()
        c_dict["name_escaped"] = escape_renpy_string(c.name)
        chars_data.append(c_dict)

    tpl_chars = env.get_template("00_characters.rpy.j2")
    out_chars = tpl_chars.render(characters=chars_data)
    safe_write_text(generated_dir / "00_characters.rpy", generated_dir, out_chars)

    # 2. 01_images.rpy
    images_data = []
    available_inline_images: set[str] = set()
    for loc in ir.locations:
        bg_name = loc.background or f"bg_{loc.id}"
        path = resolve_image_path(game_dir, "bg", bg_name, f"images/placeholder/{bg_name}.png")
        images_data.append({"name": bg_name, "path": path})
    for char in ir.characters:
        if char.portrait:
            path = resolve_image_path(
                game_dir,
                "sprite",
                char.portrait,
                f"images/placeholder/sprite_{char.portrait}.png",
            )
            images_data.append({"name": char.portrait, "path": path})
    for ch in ir.chapters:
        for sc in ch.scenes:
            for beat in sc.beats:
                if isinstance(beat, ImageBeat) and beat.asset_id not in available_inline_images:
                    inline_path = find_image_path(game_dir, "inline", beat.asset_id)
                    if inline_path:
                        images_data.append({"name": beat.asset_id, "path": inline_path})
                        available_inline_images.add(beat.asset_id)

    tpl_imgs = env.get_template("01_images.rpy.j2")
    out_imgs = tpl_imgs.render(images=images_data)
    safe_write_text(generated_dir / "01_images.rpy", generated_dir, out_imgs)

    # 3. 02_index.rpy
    chapters_meta = []
    for ch in ir.chapters:
        scenes_meta = []
        for sc in ch.scenes:
            if sc.beats:  # skip empty scenes
                scenes_meta.append(
                    {
                        "id": sc.id,
                        "title": sc.title or sc.id,
                        "label": f"{ch.id}__{sc.id}" if "__" not in sc.id else sc.id,
                    }
                )
        chapters_meta.append(
            {
                "id": ch.id,
                "title": escape_renpy_string(ch.title),
                "label": ch.id,
                "order": ch.order,
                "scenes": scenes_meta,
            }
        )
    tpl_idx = env.get_template("02_index.rpy.j2")
    first_background = None
    for ch in ir.chapters:
        for sc in ch.scenes:
            if not sc.beats:
                continue
            loc_obj = next((loc for loc in ir.locations if loc.id == sc.location), None)
            first_background = loc_obj.background if loc_obj else f"bg_{sc.location}"
            break
        if first_background:
            break

    out_idx = tpl_idx.render(
        chapters_json=json.dumps(chapters_meta, indent=2),
        story_title_escaped=escape_renpy_string(ir.story.title),
        menu_background_literal=(json.dumps(first_background) if first_background else "None"),
        show_mechanics_default=(config.render.show_mechanics_default if config else False),
    )
    safe_write_text(generated_dir / "02_index.rpy", generated_dir, out_idx)

    # Gather character names for filtering
    character_names = set()
    for c in ir.characters:
        character_names.add(c.name.lower())
        for alias in getattr(c, "aliases", []):
            character_names.add(alias.lower())

    # 4. Chapters (ch_*.rpy)
    tpl_ch = env.get_template("chapter.rpy.j2")
    for i, ch in enumerate(ir.chapters):
        next_ch_id = ir.chapters[i + 1].id if i + 1 < len(ir.chapters) else None

        scenes_data = []
        previous_scene_id = None
        previous_background = None
        previous_staging: dict[str, str] = {}
        for sc in ch.scenes:
            if len(sc.beats) == 0:
                continue

            loc_obj = next((loc for loc in ir.locations if loc.id == sc.location), None)
            bg = loc_obj.background if loc_obj else f"bg_{sc.location}"

            # Staging sprites: calculate balanced positions based on cast size
            num_cast = len(sc.cast)
            if num_cast == 1:
                positions = ["center"]
            elif num_cast == 2:
                positions = ["left", "right"]
            elif num_cast == 3:
                positions = ["left", "center", "right"]
            elif num_cast == 4:
                positions = ["left", "left_center", "right_center", "right"]
            else:
                positions = ["left", "left_center", "center", "right_center", "right"]

            show_sprites = [
                {"id": c_id, "position": positions[idx if idx < len(positions) else -1]}
                for idx, c_id in enumerate(sc.cast)
            ]
            staging = {item["id"]: item["position"] for item in show_sprites}
            changed_sprites = [
                item
                for item in show_sprites
                if previous_staging.get(item["id"]) != item["position"]
            ]
            hidden_sprites = [char_id for char_id in previous_staging if char_id not in staging]

            filtered_beats = []
            for idx, b in enumerate(sc.beats):
                b_text = (getattr(b, "text", None) or getattr(b, "raw", None) or "").strip()
                b_type = getattr(b, "type", "narration")
                if b_type == "narration":
                    if idx == 0 and sc.title and b_text.lower() == sc.title.lower():
                        continue
                    if b_text in ("---", "___", "***"):
                        continue
                    if is_orphaned_attribution(b_text, character_names):
                        continue
                if isinstance(b, ImageBeat) and b.asset_id not in available_inline_images:
                    continue
                filtered_beats.append(b)

            render_mode = config.render.mode if config else "adv"
            nvl_run_len = config.render.nvl_run_length if config else 4
            beat_groups = group_scene_beats(
                filtered_beats, mode=render_mode, nvl_run_length=nvl_run_len
            )
            scenes_data.append(
                {
                    "id": sc.id,
                    "title": sc.title,
                    "title_escaped": escape_renpy_string(sc.title) if sc.title else "",
                    "label": sc.id,
                    "background": bg,
                    "previous_scene_literal": (
                        json.dumps(previous_scene_id) if previous_scene_id else "None"
                    ),
                    "background_changed": previous_background != bg,
                    "all_sprites": show_sprites,
                    "show_sprites": changed_sprites,
                    "hide_sprites": hidden_sprites,
                    "beat_groups": beat_groups,
                }
            )
            previous_scene_id = sc.id
            previous_background = bg
            previous_staging = staging

        ch_out = tpl_ch.render(chapter=ch, scenes=scenes_data, next_chapter_id=next_ch_id)
        safe_write_text(generated_dir / f"{ch.id}.rpy", generated_dir, ch_out)

    # 5. zz_entry.rpy
    first_ch = ir.chapters[0].id if ir.chapters else None
    tpl_entry = env.get_template("zz_entry.rpy.j2")
    out_entry = tpl_entry.render(first_chapter_label=first_ch)
    safe_write_text(generated_dir / "zz_entry.rpy", generated_dir, out_entry)

    # 6. Stale bytecode cleanup (04-RENPY-OUTPUT-SPEC §1)
    for rpyc_file in generated_dir.glob("*.rpyc"):
        rpy_counterpart = rpyc_file.with_suffix(".rpy")
        if not rpy_counterpart.exists():
            rpyc_file.unlink()

    return generated_dir
