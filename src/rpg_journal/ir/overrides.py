"""Loading, applying, diffing, and pruning human overrides (overrides.jsonl).

Follows Section 6 of 03-IR-SPEC.md.
"""

import json
from pathlib import Path
from typing import Any

from rpg_journal.errors import DiagnosticCollector
from rpg_journal.ir.models import IR

ALLOWED_BEAT_OVERRIDE_FIELDS = {
    "text",
    "raw",
    "speaker_id",
    "type",
    "render",
    "tone",
    "question",
    "answer",
}

ALLOWED_SCOPES = {"character", "location", "scene", "chapter"}


def load_overrides(overrides_path: Path) -> list[dict[str, Any]]:
    """Load JSONL overrides file into list of dictionaries."""
    if not overrides_path.exists():
        return []

    overrides = []
    with open(overrides_path, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line_str = line.strip()
            if not line_str or line_str.startswith("#"):
                continue
            try:
                data = json.loads(line_str)
                overrides.append(data)
            except json.JSONDecodeError as e:
                raise ValueError(
                    f"Malformed JSON on line {line_num} of {overrides_path}: {e}"
                ) from e

    return overrides


def apply_overrides(
    ir: IR,
    overrides: list[dict[str, Any]],
    collector: DiagnosticCollector | None = None,
) -> tuple[IR, list[str]]:
    """Apply overrides to IR in-place or returning updated IR.

    Sets provenance[field] = 'human' for any modified field.
    Returns (updated_ir, list_of_orphaned_beat_ids).
    """
    # Index beats by ID
    beat_map = {}
    for chapter in ir.chapters:
        for scene in chapter.scenes:
            for beat in scene.beats:
                beat_map[beat.id] = beat

    # Index scopes by ID
    char_map = {c.id: c for c in ir.characters}
    loc_map = {loc.id: loc for loc in ir.locations}
    scene_map = {}
    chapter_map = {ch.id: ch for ch in ir.chapters}
    for ch in ir.chapters:
        for sc in ch.scenes:
            scene_map[sc.id] = sc

    orphans = []

    for entry in overrides:
        if "beat" in entry:
            beat_id = entry["beat"]
            patch = entry.get("set", {})
            if beat_id not in beat_map:
                orphans.append(beat_id)
                if collector:
                    collector.warning(
                        "W-ORPHAN-OVERRIDE",
                        f"Override references missing beat '{beat_id}'",
                    )
                continue

            beat = beat_map[beat_id]
            for key, val in patch.items():
                if key not in ALLOWED_BEAT_OVERRIDE_FIELDS:
                    raise ValueError(f"Field '{key}' is not allowed in beat overrides.")
                if hasattr(beat, key):
                    setattr(beat, key, val)
                    beat.provenance[key] = "human"

        elif "scope" in entry:
            scope = entry["scope"]
            target_id = entry.get("id")
            patch = entry.get("set", {})

            if scope not in ALLOWED_SCOPES:
                raise ValueError(f"Invalid override scope '{scope}'.")

            target_obj = None
            if scope == "character":
                target_obj = char_map.get(target_id)
            elif scope == "location":
                target_obj = loc_map.get(target_id)
            elif scope == "scene":
                target_obj = scene_map.get(target_id)
            elif scope == "chapter":
                target_obj = chapter_map.get(target_id)

            if target_obj is None:
                if collector:
                    collector.warning(
                        "W-ORPHAN-OVERRIDE",
                        f"Override references missing {scope} '{target_id}'",
                    )
                continue

            for key, val in patch.items():
                if hasattr(target_obj, key):
                    setattr(target_obj, key, val)
                    if hasattr(target_obj, "provenance"):
                        target_obj.provenance[key] = "human"

    # Re-validate cross references
    ir = IR.model_validate(ir.model_dump())
    return ir, orphans


def diff_ir(clean_ir: IR, edited_ir: IR) -> list[dict[str, Any]]:
    """Diff clean_ir vs edited_ir and return override list for rpgj freeze."""
    clean_beats = {
        beat.id: beat for ch in clean_ir.chapters for sc in ch.scenes for beat in sc.beats
    }
    edited_beats = {
        beat.id: beat for ch in edited_ir.chapters for sc in ch.scenes for beat in sc.beats
    }

    deltas = []

    for beat_id, edited_beat in edited_beats.items():
        if beat_id not in clean_beats:
            continue
        clean_beat = clean_beats[beat_id]
        changes = {}

        for field_name in ALLOWED_BEAT_OVERRIDE_FIELDS:
            if hasattr(edited_beat, field_name) and hasattr(clean_beat, field_name):
                edited_val = getattr(edited_beat, field_name)
                clean_val = getattr(clean_beat, field_name)
                if edited_val != clean_val:
                    changes[field_name] = edited_val

        if changes:
            deltas.append({"beat": beat_id, "set": changes})

    return deltas


def prune_overrides(
    overrides: list[dict[str, Any]], orphaned_beat_ids: set[str]
) -> list[dict[str, Any]]:
    """Return filtered list of overrides with orphaned beat IDs removed."""
    return [entry for entry in overrides if entry.get("beat") not in orphaned_beat_ids]
