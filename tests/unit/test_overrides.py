"""Unit tests for override application, diffing, and pruning."""

from rpg_journal.errors import DiagnosticCollector
from rpg_journal.ir.models import (
    IR,
    Chapter,
    Character,
    DialogueBeat,
    Location,
    NarrationBeat,
    Scene,
    SourceInfo,
    StoryInfo,
)
from rpg_journal.ir.overrides import apply_overrides, diff_ir, prune_overrides


def build_test_ir() -> IR:
    char = Character(id="kael", name="Kael Ardan")
    loc = Location(id="chapel", name="Chapel")
    source = SourceInfo(file="session1.md", line=1)

    beat1 = NarrationBeat(id="ch1-1", text="First line", source=source)
    beat2 = DialogueBeat(id="ch1-2", text="Hello", speaker_id="kael", source=source)
    scene = Scene(id="ch1__sc01", location="chapel", cast=["kael"], beats=[beat1, beat2])
    chapter = Chapter(id="ch1", title="Ch 1", order=1, source=source, scenes=[scene])
    story = StoryInfo(title="Story", author="Author", source=source)

    return IR(story=story, characters=[char], locations=[loc], chapters=[chapter])


def test_apply_overrides():
    ir = build_test_ir()
    overrides = [
        {"beat": "ch1-1", "set": {"render": "hidden"}},
        {"beat": "ch1-2", "set": {"text": "Updated text"}},
    ]
    collector = DiagnosticCollector()
    updated_ir, orphans = apply_overrides(ir, overrides, collector)

    assert len(orphans) == 0
    beat1 = updated_ir.chapters[0].scenes[0].beats[0]
    beat2 = updated_ir.chapters[0].scenes[0].beats[1]

    assert beat1.render == "hidden"
    assert beat1.provenance.get("render") == "human"
    assert beat2.text == "Updated text"
    assert beat2.provenance.get("text") == "human"


def test_apply_overrides_orphans():
    ir = build_test_ir()
    overrides = [{"beat": "missing-beat-id", "set": {"render": "hidden"}}]
    collector = DiagnosticCollector()
    _, orphans = apply_overrides(ir, overrides, collector)

    assert len(orphans) == 1
    assert "missing-beat-id" in orphans
    assert collector.has_errors is False
    assert len(collector.warnings) == 1


def test_diff_ir():
    clean_ir = build_test_ir()
    edited_ir = build_test_ir()
    edited_beat = edited_ir.chapters[0].scenes[0].beats[1]
    edited_beat.text = "Changed dialogue text"

    deltas = diff_ir(clean_ir, edited_ir)
    assert len(deltas) == 1
    assert deltas[0]["beat"] == "ch1-2"
    assert deltas[0]["set"] == {"text": "Changed dialogue text"}


def test_prune_overrides():
    overrides = [
        {"beat": "ch1-1", "set": {"render": "hidden"}},
        {"beat": "orphan-id", "set": {"text": "bad"}},
    ]
    pruned = prune_overrides(overrides, {"orphan-id"})
    assert len(pruned) == 1
    assert pruned[0]["beat"] == "ch1-1"
