"""Exhaustive unit tests for Ren'Py string escaping (escape.py)."""

from rpg_journal.render.escape import escape_renpy_string


def test_escape_quotes():
    assert escape_renpy_string('He said "no".') == 'He said \\"no\\".'


def test_escape_backslashes():
    assert escape_renpy_string(r"C:\path\to\thing") == r"C:\\path\\to\\thing"


def test_escape_braces_and_tags():
    assert escape_renpy_string("{color=#ff0000}red") == "{{color=#ff0000}red"


def test_escape_brackets_and_interpolation():
    assert escape_renpy_string("[player_name]") == "[[player_name]"


def test_escape_pre_escaped():
    assert escape_renpy_string("{{already escaped}}") == "{{{{already escaped}}"


def test_escape_emphasis():
    assert (
        escape_renpy_string("**bold** and *italic* and _underscore_")
        == "{b}bold{/b} and {i}italic{/i} and {i}underscore{/i}"
    )


def test_escape_tag_inside_emphasis():
    assert (
        escape_renpy_string("**{color=#f00}nope{/color}**") == "{b}{{color=#f00}nope{{/color}{/b}"
    )


def test_escape_newlines():
    assert escape_renpy_string("line one\nline two") == "line one\\nline two"


def test_escape_percent_and_backtick():
    assert escape_renpy_string("100% sure `code`") == "100% sure `code`"


def test_escape_unicode():
    unicode_str = "✨ Hello 世界 مرحبا بالعالم"
    assert escape_renpy_string(unicode_str) == unicode_str


def test_escape_empty_and_none():
    assert escape_renpy_string("") == ""
    assert escape_renpy_string(None) == ""


def test_escape_large_paragraph():
    large = "Paragraph text " * 400
    escaped = escape_renpy_string(large)
    assert len(escaped) == len(large)
