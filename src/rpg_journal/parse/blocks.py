"""Markdown block parsing, line tracking, and Obsidian syntax extraction."""

import re
from dataclasses import dataclass, field
from typing import Any

import frontmatter


@dataclass
class ParsedBlock:
    """A raw block extracted from a Markdown file."""

    raw_text: str
    clean_text: str
    line_number: int
    kind: str
    heading_level: int = 0
    tags: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


def process_obsidian_syntax(text: str) -> tuple[str, list[str], list[str]]:
    """Process Obsidian syntax (wikilinks, tags, comments, callouts, highlights).

    Returns (clean_text, tags, links).
    """
    tags = []
    links = []

    # 1. Strip comments %%...%%
    clean = re.sub(r"%%.*?%%", "", text, flags=re.DOTALL)

    # 2. Extract and unwrap callouts > [!type] Title
    callout_match = re.match(r"^\s*>\s*\[!([\w-]+)\][^\n]*", clean)
    if callout_match:
        callout_type = callout_match.group(1).lower()
        tags.append(f"callout-{callout_type}")
        clean = re.sub(r"^\s*>\s*\[![\w-]+\][^\n]*\n?", "", clean)

    # 3. Extract wikilinks [[Note|display]] and [[Note]]
    def replace_wikilink(match: re.Match[str]) -> str:
        target = match.group(1).strip()
        display = match.group(3).strip() if match.group(3) else target
        links.append(target)
        return display

    clean = re.sub(r"\[\[([^\|\]]+)(\|([^\]]+))?\]\]", replace_wikilink, clean)

    # 4. Extract tags #tag (must be preceded by whitespace or start of line)
    def replace_tag(match: re.Match[str]) -> str:
        prefix = match.group(1)
        tag = match.group(2)
        tags.append(tag.lower())
        return prefix

    clean = re.sub(r"(\s|^)#([a-zA-Z0-9_\-]+)\b", replace_tag, clean)

    # 5. Unwrap highlights ==text== -> text
    clean = re.sub(r"==(.*?)==", r"\1", clean)

    # Clean up residual whitespace
    clean = re.sub(r"[ \t]+", " ", clean).strip()

    return clean, tags, links


def parse_markdown_blocks(content: str) -> tuple[dict[str, Any], list[ParsedBlock]]:
    """Parse Markdown content into YAML frontmatter and a flat list of line-tracked ParsedBlocks."""
    try:
        post = frontmatter.loads(content)
        fm_data = dict(post.metadata)
        body = post.content
    except Exception:
        fm_data = {}
        body = content

    # Calculate body start line offset (accounting for YAML frontmatter)
    start_line = 1
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            fm_lines = parts[1].count("\n") + 2
            start_line = fm_lines + 1

    blocks: list[ParsedBlock] = []
    lines_body = body.splitlines()
    curr_line = start_line

    i = 0
    while i < len(lines_body):
        line = lines_body[i]
        line_num = curr_line + i

        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        # Check block types
        # 1. Thematic break
        if re.match(r"^(\*{3,}|-{3,}|_{3,})$", stripped):
            blocks.append(
                ParsedBlock(
                    raw_text=line,
                    clean_text="---",
                    line_number=line_num,
                    kind="thematic_break",
                )
            )
            i += 1
            continue

        # 2. Heading
        heading_match = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            h_text = heading_match.group(2).strip()
            clean_text, tags, links = process_obsidian_syntax(h_text)
            blocks.append(
                ParsedBlock(
                    raw_text=line,
                    clean_text=clean_text,
                    line_number=line_num,
                    kind="heading",
                    heading_level=level,
                    tags=tags,
                    links=links,
                )
            )
            i += 1
            continue

        # 3. Blockquote (accumulate contiguous blockquote lines)
        if stripped.startswith(">"):
            bq_lines = [line]
            j = i + 1
            while j < len(lines_body) and lines_body[j].strip().startswith(">"):
                bq_lines.append(lines_body[j])
                j += 1
            raw_bq = "\n".join(bq_lines)
            clean_bq, tags, links = process_obsidian_syntax(raw_bq)
            blocks.append(
                ParsedBlock(
                    raw_text=raw_bq,
                    clean_text=clean_bq,
                    line_number=line_num,
                    kind="blockquote",
                    tags=tags,
                    links=links,
                )
            )
            i = j
            continue

        # 4. Task list item
        task_match = re.match(r"^\s*-\s*\[([ xX])\]\s+(.*)$", line)
        if task_match:
            clean_text, tags, links = process_obsidian_syntax(line)
            blocks.append(
                ParsedBlock(
                    raw_text=line,
                    clean_text=clean_text,
                    line_number=line_num,
                    kind="task_item",
                    tags=tags,
                    links=links,
                )
            )
            i += 1
            continue

        # 5. Image embed ![[x.png]] or ![](x.png)
        img_match = re.match(r"^\s*!\[\[([^\]]+)\]\]\s*$", stripped) or re.match(
            r"^\s*!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped
        )
        if img_match:
            blocks.append(
                ParsedBlock(
                    raw_text=line,
                    clean_text=stripped,
                    line_number=line_num,
                    kind="image",
                )
            )
            i += 1
            continue

        # 6. Paragraph (accumulate contiguous non-blank, non-special lines)
        p_lines = [line]
        j = i + 1
        while j < len(lines_body):
            nxt = lines_body[j].strip()
            if (
                not nxt
                or nxt.startswith("#")
                or nxt.startswith(">")
                or nxt.startswith("- [")
                or nxt.startswith("![[")
                or re.match(r"^(\*{3,}|-{3,}|_{3,})$", nxt)
            ):
                break
            p_lines.append(lines_body[j])
            j += 1

        raw_p = "\n".join(p_lines)
        clean_p, tags, links = process_obsidian_syntax(raw_p)
        blocks.append(
            ParsedBlock(
                raw_text=raw_p,
                clean_text=clean_p,
                line_number=line_num,
                kind="paragraph",
                tags=tags,
                links=links,
            )
        )
        i = j

    return fm_data, blocks
