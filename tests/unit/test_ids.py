"""Unit tests for ID generation algorithms (ids.py)."""

from rpg_journal.ir.ids import (
    make_beat_id,
    make_chapter_id,
    make_scene_id,
    normalize_text,
    slugify,
)


def test_normalize_text():
    assert normalize_text("  hello   world  ") == "hello world"
    assert normalize_text("line\n\tbreak") == "line break"
    # Unicode NFC normalisation test
    assert normalize_text("e\u0301") == "\u00e9"


def test_make_beat_id():
    bid1 = make_beat_id("ch01", "Kael pressed a shoulder to the door.")
    bid2 = make_beat_id("ch01", "Kael pressed a shoulder to the door.")
    assert bid1 == bid2
    assert bid1.startswith("ch01-")

    # Duplicate occurrences index
    bid_dup = make_beat_id("ch01", "Kael pressed a shoulder to the door.", occurrence_index=2)
    assert bid_dup == f"{bid1}-2"


def test_slugify():
    assert slugify("The Drowned Chapel") == "the_drowned_chapel"
    assert slugify("04 Drowned Chapel") == "s_04_drowned_chapel"
    assert slugify("Hello!!! World???") == "hello_world"
    assert slugify("---") == "item"


def test_make_chapter_id():
    assert make_chapter_id("The Drowned Chapel", session=4) == "s04_the_drowned_chapel"
    assert make_chapter_id("The Drowned Chapel") == "the_drowned_chapel"


def test_make_scene_id():
    assert make_scene_id("s04_drowned_chapel", 1) == "s04_drowned_chapel__sc01"
    assert make_scene_id("s04_drowned_chapel", 12) == "s04_drowned_chapel__sc12"
