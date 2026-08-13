"""Unit tests for IR models and serialization."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from rpg_journal.ir.models import (
    IR,
    Chapter,
    Character,
    DialogueBeat,
    Location,
    Scene,
    SourceInfo,
    StoryInfo,
    dump_ir_json,
)


def test_character_validation():
    char = Character(id="kael", name="Kael Ardan")
    assert char.id == "kael"
    assert char.color.startswith("#")

    with pytest.raises(ValidationError):
        Character(id="Invalid ID", name="Bad")


def test_location_validation():
    loc = Location(id="drowned_chapel", name="The Drowned Chapel")
    assert loc.id == "drowned_chapel"

    with pytest.raises(ValidationError):
        Location(id="123_invalid", name="Bad")


def test_ir_cross_reference_validation():
    char = Character(id="kael", name="Kael Ardan")
    loc = Location(id="chapel", name="Chapel")
    source = SourceInfo(file="session1.md")

    valid_beat = DialogueBeat(
        id="ch1-1",
        text="Hello",
        speaker_id="kael",
        source=source,
    )
    valid_scene = Scene(
        id="ch1__sc01",
        location="chapel",
        cast=["kael"],
        beats=[valid_beat],
    )
    valid_chapter = Chapter(
        id="ch1",
        title="Chapter 1",
        order=1,
        source=source,
        scenes=[valid_scene],
    )
    story = StoryInfo(title="Test Story", author="Author", source=source)

    ir = IR(
        story=story,
        characters=[char],
        locations=[loc],
        chapters=[valid_chapter],
    )
    assert len(ir.chapters) == 1

    # Invalid speaker cross reference
    invalid_beat = DialogueBeat(
        id="ch1-2",
        text="Hi",
        speaker_id="unknown",
        source=source,
    )
    invalid_scene = Scene(id="ch1__sc02", beats=[invalid_beat])
    invalid_chapter = Chapter(
        id="ch1_bad", title="Bad", order=2, source=source, scenes=[invalid_scene]
    )

    with pytest.raises(ValidationError) as exc_info:
        IR(
            story=story,
            characters=[char],
            locations=[loc],
            chapters=[invalid_chapter],
        )
    assert "unknown speaker" in str(exc_info.value)


def test_dump_ir_json():
    char = Character(id="kael", name="Kael Ardan")
    source = SourceInfo(file="session1.md")
    story = StoryInfo(title="Test Story", author="Author", source=source)
    ir = IR(story=story, characters=[char])

    json_str = dump_ir_json(ir)
    assert '"ir_version": "1.0"' in json_str
    assert json_str.endswith("\n")


def test_golden_ir_roundtrip(fixtures_dir: Path, update_golden: bool):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    raw_json = golden_file.read_text(encoding="utf-8")

    ir = IR.model_validate_json(raw_json)
    dumped_json = dump_ir_json(ir)

    if update_golden:
        golden_file.write_text(dumped_json, encoding="utf-8")
        return

    assert raw_json == dumped_json
