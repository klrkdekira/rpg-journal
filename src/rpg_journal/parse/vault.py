"""Vault discovery, exclusion, ordering, and full vault parsing into IR."""

import re
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from rpg_journal.config import Config
from rpg_journal.errors import DiagnosticCollector
from rpg_journal.ir.ids import (
    make_chapter_id,
    make_scene_id,
    slugify,
)
from rpg_journal.ir.models import (
    IR,
    Chapter,
    Character,
    Location,
    Scene,
    SourceInfo,
    StoryInfo,
)
from rpg_journal.parse.blocks import parse_markdown_blocks
from rpg_journal.parse.classify import classify_block
from rpg_journal.parse.rules import compile_rules

CAST_DIR_NAMES = {"characters", "npcs", "cast"}


def is_excluded(rel_path: Path, exclude_patterns: tuple[str, ...]) -> bool:
    """Check if relative file path matches any exclusion glob pattern."""
    path_str = str(rel_path)
    for pattern in exclude_patterns:
        if fnmatch(path_str, pattern) or fnmatch(rel_path.name, pattern):
            return True
    return False


def is_cast_file(rel_path: Path) -> bool:
    """Check if relative path is inside a designated cast directory."""
    return any(part.lower() in CAST_DIR_NAMES for part in rel_path.parts[:-1])


def natural_sort_key(s: str) -> list[int | str]:
    """Natural sort key for path strings (Session 2 before Session 10)."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r"(\d+)", s)]


def parse_cast_file(file_path: Path, rel_path: Path) -> Character:
    """Parse a character cast file under Characters/ into a Character model."""
    content = file_path.read_text(encoding="utf-8")
    fm, blocks = parse_markdown_blocks(content)

    char_id = slugify(fm.get("id") or file_path.stem)
    name = fm.get("name") or file_path.stem
    aliases = fm.get("aliases", [])
    if isinstance(aliases, str):
        aliases = [aliases]

    color = fm.get("color")
    portrait = fm.get("portrait")
    is_pc = bool(fm.get("is_pc", False))

    description = None
    desc_lines = [b.clean_text for b in blocks if b.kind not in ("heading", "thematic_break")]
    if desc_lines:
        description = " ".join(desc_lines)

    kwargs = {
        "id": char_id,
        "name": name,
        "aliases": aliases,
        "portrait": portrait,
        "is_pc": is_pc,
        "description": description,
        "provenance": {"description": "journal"},
    }
    if color:
        kwargs["color"] = color

    return Character(**kwargs)


def parse_vault(
    vault_path: Path,
    config: Config,
    collector: DiagnosticCollector | None = None,
) -> IR:
    """Parse an Obsidian Markdown vault into a validated IR model."""
    if not vault_path.exists():
        raise ValueError(f"Vault path does not exist: {vault_path}")

    all_files = sorted(vault_path.rglob("*.md"))
    exclude_globs = config.parse.exclude

    cast_files: list[tuple[Path, Path]] = []
    chapter_files: list[tuple[Path, Path]] = []

    for file_path in all_files:
        rel_path = file_path.relative_to(vault_path)
        if is_excluded(rel_path, exclude_globs):
            continue

        # Peek frontmatter for rpgj: ignore
        try:
            content = file_path.read_text(encoding="utf-8")
            if "rpgj: ignore" in content:
                continue
        except Exception:
            pass

        if is_cast_file(rel_path):
            cast_files.append((file_path, rel_path))
        else:
            chapter_files.append((file_path, rel_path))

    # Parse characters
    characters: list[Character] = []
    for file_path, rel_path in cast_files:
        try:
            char = parse_cast_file(file_path, rel_path)
            characters.append(char)
        except Exception as e:
            if collector:
                collector.error(
                    "E-CAST-PARSE",
                    f"Failed to parse cast file {rel_path}: {e}",
                    file=rel_path,
                )

    # Sort chapter files
    chapter_meta: list[tuple[Any, Path, Path, dict[str, Any], str]] = []
    for file_path, rel_path in chapter_files:
        content = file_path.read_text(encoding="utf-8")
        fm, _ = parse_markdown_blocks(content)

        order_val = fm.get("order") if fm.get("order") is not None else fm.get("session")
        if order_val is None:
            order_val = 999999

        date_val = str(fm.get("date") or "")
        chapter_meta.append((order_val, date_val, rel_path, file_path, fm, content))

    # Sort by (order, date, natural_path_sort)
    chapter_meta.sort(key=lambda x: (x[0], x[1], natural_sort_key(str(x[2]))))

    compiled_rules = compile_rules(config.parse.mechanic_rules)
    chapters: list[Chapter] = []
    locations_dict: dict[str, Location] = {}
    chapter_ids_seen: set[str] = set()

    for idx, (order_val, date_val, rel_path, file_path, fm, content) in enumerate(chapter_meta, 1):
        fm, blocks = parse_markdown_blocks(content)
        session_num = fm.get("session")

        title = fm.get("title")
        if not title:
            # Look for Heading 1 block
            h1 = next(
                (b for b in blocks if b.kind == "heading" and b.heading_level == 1),
                None,
            )
            title = h1.clean_text if h1 else file_path.stem

        ch_id = make_chapter_id(file_path.stem, session=session_num)
        if ch_id in chapter_ids_seen:
            if collector:
                collector.error(
                    "E-DUPLICATE-ID",
                    f"Duplicate chapter ID generated: {ch_id}",
                    file=rel_path,
                )
            ch_id = f"{ch_id}_{idx}"
        chapter_ids_seen.add(ch_id)

        default_loc_name = fm.get("location") or config.project.title.lower().replace(" ", "_")
        default_loc_id = slugify(default_loc_name)
        if default_loc_id not in locations_dict:
            locations_dict[default_loc_id] = Location(
                id=default_loc_id,
                name=default_loc_name.replace("_", " ").title(),
                background=f"bg_{default_loc_id}",
            )

        # Build scenes and beats
        scenes: list[Scene] = []
        scene_beats = []
        scene_idx = 1
        scene_title = None
        scene_loc_id = default_loc_id
        occ_map: dict[str, int] = {}

        for b in blocks:
            # Heading 2 or 3 or thematic break starts a new scene
            if (b.kind == "heading" and b.heading_level in (2, 3)) or b.kind == "thematic_break":
                if scene_beats or scene_idx == 1:
                    sc_id = make_scene_id(ch_id, scene_idx)
                    scenes.append(
                        Scene(
                            id=sc_id,
                            title=scene_title,
                            location=scene_loc_id,
                            cast=[c.id for c in characters],
                            beats=scene_beats,
                        )
                    )
                    scene_idx += 1
                    scene_beats = []
                if b.kind == "heading":
                    scene_title = b.clean_text

            beats = classify_block(b, ch_id, rel_path, occ_map, compiled_rules, characters)
            scene_beats.extend(beats)

        # Final scene flush
        if scene_beats or not scenes:
            sc_id = make_scene_id(ch_id, scene_idx)
            scenes.append(
                Scene(
                    id=sc_id,
                    title=scene_title,
                    location=scene_loc_id,
                    cast=[c.id for c in characters],
                    beats=scene_beats,
                )
            )

        source_info = SourceInfo(file=str(rel_path))
        chapter = Chapter(
            id=ch_id,
            title=title,
            order=order_val if isinstance(order_val, int) and order_val != 999999 else idx,
            date=str(fm.get("date")) if fm.get("date") else None,
            source=source_info,
            frontmatter=fm,
            scenes=scenes,
        )
        chapters.append(chapter)

    story_source = SourceInfo(
        vault=str(vault_path),
        file_count=len(chapter_files),
        config_digest=config.config_digest[:8],
    )
    story_info = StoryInfo(
        title=config.project.title,
        author=config.project.author,
        source=story_source,
    )

    ir = IR(
        story=story_info,
        characters=characters,
        locations=list(locations_dict.values()),
        chapters=chapters,
    )
    return ir
