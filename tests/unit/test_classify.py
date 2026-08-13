"""Unit tests for block classification and rule matching."""

from pathlib import Path

from rpg_journal.config import ParseConfig
from rpg_journal.ir.models import (
    DialogueBeat,
    MechanicBeat,
    MetaBeat,
    NarrationBeat,
    OracleBeat,
    ThoughtBeat,
)
from rpg_journal.parse.blocks import ParsedBlock
from rpg_journal.parse.classify import classify_block
from rpg_journal.parse.rules import compile_rules


def test_classify_narration():
    block = ParsedBlock(
        raw_text="Simple narration text.",
        clean_text="Simple narration text.",
        line_number=10,
        kind="paragraph",
    )
    rules = compile_rules(ParseConfig().mechanic_rules)
    beats = classify_block(block, "ch1", Path("s1.md"), {}, rules, [])

    assert len(beats) == 1
    assert isinstance(beats[0], NarrationBeat)
    assert beats[0].text == "Simple narration text."


def test_classify_dialogue():
    block = ParsedBlock(
        raw_text='"We are not getting through that," he said.',
        clean_text='"We are not getting through that," he said.',
        line_number=12,
        kind="paragraph",
    )
    rules = compile_rules(ParseConfig().mechanic_rules)
    beats = classify_block(block, "ch1", Path("s1.md"), {}, rules, [])

    assert len(beats) == 1
    assert isinstance(beats[0], DialogueBeat)
    assert beats[0].text == "We are not getting through that,"
    assert beats[0].attribution_hint == "he said."


def test_classify_thought():
    block = ParsedBlock(
        raw_text="*Something moved in the dark.*",
        clean_text="*Something moved in the dark.*",
        line_number=14,
        kind="paragraph",
    )
    rules = compile_rules(ParseConfig().mechanic_rules)
    beats = classify_block(block, "ch1", Path("s1.md"), {}, rules, [])

    assert len(beats) == 1
    assert isinstance(beats[0], ThoughtBeat)
    assert beats[0].text == "Something moved in the dark."


def test_classify_oracle():
    block = ParsedBlock(
        raw_text="> Oracle: Is the door barred? **Yes, and...** (roll 87)",
        clean_text="Oracle: Is the door barred? **Yes, and...** (roll 87)",
        line_number=16,
        kind="blockquote",
    )
    rules = compile_rules(ParseConfig().mechanic_rules)
    beats = classify_block(block, "ch1", Path("s1.md"), {}, rules, [])

    assert len(beats) == 1
    assert isinstance(beats[0], OracleBeat)
    assert beats[0].question == "Is the door barred?"
    assert beats[0].answer == "Yes, and..."
    assert beats[0].roll == 87


def test_classify_mechanic():
    block = ParsedBlock(
        raw_text="- [ ] Vow: find the reliquary (dangerous)",
        clean_text="- [ ] Vow: find the reliquary (dangerous)",
        line_number=18,
        kind="task_item",
    )
    rules = compile_rules(ParseConfig().mechanic_rules)
    beats = classify_block(block, "ch1", Path("s1.md"), {}, rules, [])

    assert len(beats) == 1
    assert isinstance(beats[0], MechanicBeat)
    assert beats[0].render == "hidden"


def test_classify_meta():
    block = ParsedBlock(
        raw_text="(OOC: I want this to be the turning point.)",
        clean_text="(OOC: I want this to be the turning point.)",
        line_number=20,
        kind="paragraph",
    )
    rules = compile_rules(ParseConfig().mechanic_rules)
    beats = classify_block(block, "ch1", Path("s1.md"), {}, rules, [])

    assert len(beats) == 1
    assert isinstance(beats[0], MetaBeat)
    assert beats[0].render == "hidden"
