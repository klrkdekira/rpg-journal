"""Ren'Py project rendering orchestrator.

Generates .rpy files under game/generated/ from IR model.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jinja2

from rpg_journal.config import Config
from rpg_journal.ir.models import IR
from rpg_journal.render.escape import escape_renpy_string

TEMPLATES_DIR = Path(__file__).parent / "templates"


@dataclass
class RenderedBeatGroup:
    is_aside: bool
    beats: list[dict[str, Any]]


def resolve_image_path(game_dir: Path, expected_rel: str, placeholder_rel: str) -> str:
    """Real art at expected_rel wins; else fall back to the generated placeholder.

    Mirrors the status check in assets/manifest.py so declarations always point
    at a file that actually exists on disk (04-RENPY-OUTPUT-SPEC §5).
    """
    if (game_dir / expected_rel).exists():
        return expected_rel
    return placeholder_rel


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


def group_scene_beats(beats: list[Any]) -> list[RenderedBeatGroup]:
    """Group consecutive aside beats into single block structures."""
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
    for loc in ir.locations:
        bg_name = loc.background or f"bg_{loc.id}"
        path = resolve_image_path(
            game_dir, f"images/bg/{bg_name}.png", f"images/placeholder/{bg_name}.png"
        )
        images_data.append({"name": bg_name, "path": path})
    for char in ir.characters:
        if char.portrait:
            path = resolve_image_path(
                game_dir,
                f"images/sprite/{char.portrait}.png",
                f"images/placeholder/sprite_{char.portrait}.png",
            )
            images_data.append({"name": char.portrait, "path": path})

    tpl_imgs = env.get_template("01_images.rpy.j2")
    out_imgs = tpl_imgs.render(images=images_data)
    safe_write_text(generated_dir / "01_images.rpy", generated_dir, out_imgs)

    # 3. 02_index.rpy
    chapters_meta = [
        {"id": ch.id, "title": escape_renpy_string(ch.title), "order": ch.order}
        for ch in ir.chapters
    ]
    tpl_idx = env.get_template("02_index.rpy.j2")
    out_idx = tpl_idx.render(
        chapters_json=json.dumps(chapters_meta, indent=2),
        story_title_escaped=escape_renpy_string(ir.story.title),
    )
    safe_write_text(generated_dir / "02_index.rpy", generated_dir, out_idx)

    # 4. Chapters (ch_*.rpy)
    tpl_ch = env.get_template("chapter.rpy.j2")
    for i, ch in enumerate(ir.chapters):
        next_ch_id = ir.chapters[i + 1].id if i + 1 < len(ir.chapters) else None

        scenes_data = []
        for sc in ch.scenes:
            loc_obj = next((loc for loc in ir.locations if loc.id == sc.location), None)
            bg = loc_obj.background if loc_obj else f"bg_{sc.location}"

            # Staging sprites
            show_sprites = [
                {"id": c_id, "position": "left" if idx == 0 else "right"}
                for idx, c_id in enumerate(sc.cast)
            ]

            beat_groups = group_scene_beats(sc.beats)
            scenes_data.append(
                {
                    "id": sc.id,
                    "title": sc.title,
                    "background": bg,
                    "show_sprites": show_sprites,
                    "hide_sprites": [],
                    "beat_groups": beat_groups,
                }
            )

        ch_out = tpl_ch.render(chapter=ch, scenes=scenes_data, next_chapter_id=next_ch_id)
        safe_write_text(generated_dir / f"{ch.id}.rpy", generated_dir, ch_out)

    # 5. zz_entry.rpy
    first_ch = ir.chapters[0].id if ir.chapters else None
    tpl_entry = env.get_template("zz_entry.rpy.j2")
    out_entry = tpl_entry.render(first_chapter_label=first_ch)
    safe_write_text(generated_dir / "zz_entry.rpy", generated_dir, out_entry)

    return generated_dir
