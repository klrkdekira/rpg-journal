"""Ren'Py string escaping and safe emphasis conversion.

Follows Section 4 of 04-RENPY-OUTPUT-SPEC.md.
"""

import re


def escape_renpy_string(text: str | None) -> str:
    """Escape text for use inside Ren'Py double-quoted strings.

    Order:
    1. \\ -> \\\\
    2. " -> \\"
    3. { -> {{
    4. [ -> [[
    5. newline -> \\n
    6. Markdown emphasis converted to {b}, {i}, {s} AFTER escaping.
    """
    if not text:
        return ""

    # 1. Backslash
    s = text.replace("\\", "\\\\")

    # 2. Quotes
    s = s.replace('"', '\\"')

    # 3. Open braces
    s = s.replace("{", "{{")

    # 4. Open brackets
    s = s.replace("[", "[[")

    # 5. Newlines
    s = s.replace("\r\n", "\\n").replace("\n", "\\n")

    # 6. Markdown emphasis conversion AFTER escaping
    # Bold **text**
    s = re.sub(r"\*\*(.*?)\*\*", r"{b}\1{/b}", s)

    # Italic *text* or _text_
    s = re.sub(r"(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)", r"{i}\1{/i}", s)
    s = re.sub(r"(?<!_)_(?!_)(.*?)(?<!_)_(?!_)", r"{i}\1{/i}", s)

    # Strikethrough ~~text~~
    s = re.sub(r"~~(.*?)~~", r"{s}\1{/s}", s)

    return s
