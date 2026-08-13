"""Block classification and dialogue/oracle parsing."""

import re
from pathlib import Path

from rpg_journal.ir.ids import make_beat_id, slugify
from rpg_journal.ir.models import (
    Beat,
    Character,
    DialogueBeat,
    ImageBeat,
    MechanicBeat,
    MetaBeat,
    NarrationBeat,
    OracleBeat,
    SourceInfo,
    ThoughtBeat,
)
from rpg_journal.parse.blocks import ParsedBlock
from rpg_journal.parse.rules import CompiledRule, match_rules


def parse_oracle_block(
    block: ParsedBlock, chapter_id: str, occ_map: dict[str, int], source: SourceInfo
) -> OracleBeat:
    """Parse oracle blockquote into structured OracleBeat."""
    raw = block.raw_text.lstrip(">").strip()
    question = None
    answer = None
    roll = None

    # Question extraction (before first ?)
    if "?" in raw:
        q_part = raw.split("?", 1)[0]
        # Strip leading Oracle: / Ask: prefix
        q_part = re.sub(r"^(Oracle|Ask|Q)[:\s]*", "", q_part, flags=re.IGNORECASE)
        question = q_part.strip() + "?"

    # Answer extraction (bolded span **...**)
    bold_match = re.search(r"\*\*(.*?)\*\*", raw)
    if bold_match:
        answer = bold_match.group(1).strip()
    elif "?" in raw:
        ans_part = raw.split("?", 1)[1].strip()
        ans_part = re.sub(r"\(roll\s*\d+\)", "", ans_part, flags=re.IGNORECASE).strip()
        if ans_part:
            answer = ans_part

    # Roll extraction (roll NN or (NN))
    roll_match = re.search(r"\b(roll\s*|d100\s*|d6\s*)?(\d{1,3})\b", raw, re.IGNORECASE)
    if roll_match:
        try:
            roll = int(roll_match.group(2))
        except ValueError:
            roll = None

    key = f"{chapter_id}-{raw}"
    occ_map[key] = occ_map.get(key, 0) + 1
    beat_id = make_beat_id(chapter_id, raw, occurrence_index=occ_map[key])

    return OracleBeat(
        id=beat_id,
        render="aside",
        raw=raw,
        question=question,
        answer=answer,
        roll=roll,
        source=source,
        provenance={"raw": "journal"},
        tags=block.tags,
        links=block.links,
    )


def resolve_speaker(attribution: str | None, cast_known: list[Character]) -> str | None:
    """Deterministically resolve speaker ID from attribution hint or screenplay prefix."""
    if not attribution:
        return None

    att_lower = attribution.lower()

    # 1. Screenplay prefix check: "Kael:" or "Kael Ardan:"
    prefix_match = re.match(r"^\s*([a-zA-Z0-9_\s]+):", attribution)
    if prefix_match:
        speaker_name = prefix_match.group(1).strip()
        spk_slug = slugify(speaker_name)
        for char in cast_known:
            if char.id == spk_slug or char.name.lower() == speaker_name.lower():
                return char.id
            if any(alias.lower() == speaker_name.lower() for alias in char.aliases):
                return char.id
        return spk_slug

    # 2. Known cast name or alias appearing in attribution hint
    for char in cast_known:
        if char.name.lower() in att_lower or char.id in att_lower:
            return char.id
        for alias in char.aliases:
            if alias.lower() in att_lower:
                return char.id

    return None


def parse_dialogue_paragraph(
    block: ParsedBlock,
    chapter_id: str,
    occ_map: dict[str, int],
    source: SourceInfo,
    cast_known: list[Character],
) -> list[Beat]:
    """Parse paragraph containing quotes into DialogueBeat(s) and NarrationBeat(s)."""
    text = block.clean_text

    # Extract quotes ("..." or “...”)
    quote_matches = list(re.finditer(r'["“](.*?)[”"]', text))
    if not quote_matches and "'" in text and '"' not in text:
        quote_matches = list(re.finditer(r"'(.*?)'", text))

    if not quote_matches:
        # Fallback to single narration beat
        key = f"{chapter_id}-{text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, text, occurrence_index=occ_map[key])
        return [
            NarrationBeat(
                id=beat_id,
                render="show",
                text=text,
                source=source,
                provenance={"text": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    beats: list[Beat] = []
    last_end = 0

    for match in quote_matches:
        q_start, q_end = match.span()
        quoted_text = match.group(1).strip()

        # Interleaved narration before quote
        if q_start > last_end:
            narr_text = text[last_end:q_start].strip()
            if narr_text:
                key = f"{chapter_id}-{narr_text}"
                occ_map[key] = occ_map.get(key, 0) + 1
                beat_id = make_beat_id(chapter_id, narr_text, occurrence_index=occ_map[key])
                beats.append(
                    NarrationBeat(
                        id=beat_id,
                        render="show",
                        text=narr_text,
                        source=source,
                        provenance={"text": "journal"},
                        tags=block.tags,
                        links=block.links,
                    )
                )

        # Attribution hint (surrounding narrative)
        att_hint = text[q_end:].strip()
        speaker_id = resolve_speaker(att_hint or text[:q_start], cast_known)

        key = f"{chapter_id}-{quoted_text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, quoted_text, occurrence_index=occ_map[key])

        provenance = {"text": "journal"}
        if speaker_id:
            provenance["speaker_id"] = "journal"

        beats.append(
            DialogueBeat(
                id=beat_id,
                render="show",
                text=quoted_text,
                speaker_id=speaker_id,
                attribution_hint=att_hint or None,
                source=source,
                provenance=provenance,
                tags=block.tags,
                links=block.links,
            )
        )
        last_end = q_end

    return beats


def classify_block(
    block: ParsedBlock,
    chapter_id: str,
    file_path: Path,
    occ_map: dict[str, int],
    compiled_rules: list[CompiledRule],
    cast_known: list[Character],
) -> list[Beat]:
    """Classify a ParsedBlock and return list of produced Beats."""
    source = SourceInfo(file=str(file_path), line=block.line_number)
    text = block.clean_text

    # 1. User config mechanic rules match
    matched_rule = match_rules(block.raw_text, compiled_rules)
    if matched_rule:
        key = f"{chapter_id}-{block.raw_text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, block.raw_text, occurrence_index=occ_map[key])
        if matched_rule.type == "oracle":
            return [parse_oracle_block(block, chapter_id, occ_map, source)]
        if matched_rule.type == "meta":
            return [
                MetaBeat(
                    id=beat_id,
                    render=matched_rule.render,  # type: ignore
                    text=text,
                    source=source,
                    provenance={"text": "journal"},
                    tags=block.tags,
                    links=block.links,
                )
            ]
        return [
            MechanicBeat(
                id=beat_id,
                render=matched_rule.render,  # type: ignore
                raw=block.raw_text.strip(),
                subtype=matched_rule.type,
                source=source,
                provenance={"raw": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    # 2. Heading 1 -> Title (consumed outside)
    if block.kind == "heading" and block.heading_level == 1:
        return []

    # 3. Blockquote starting > Oracle: / > Ask: / > Q:
    if block.kind == "blockquote" and re.match(
        r"^\s*>\s*(Oracle|Ask|Q)[:\s]", block.raw_text, re.IGNORECASE
    ):
        return [parse_oracle_block(block, chapter_id, occ_map, source)]

    # 4. Other blockquote
    if block.kind == "blockquote":
        if "?" in block.raw_text or re.search(r"\b(roll|yes|no)\b", block.raw_text, re.IGNORECASE):
            return [parse_oracle_block(block, chapter_id, occ_map, source)]
        key = f"{chapter_id}-{text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, text, occurrence_index=occ_map[key])
        return [
            NarrationBeat(
                id=beat_id,
                render="show",
                text=text,
                source=source,
                provenance={"text": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    # 5. Task list item - [ ] / - [x]
    if block.kind == "task_item":
        key = f"{chapter_id}-{block.raw_text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, block.raw_text, occurrence_index=occ_map[key])
        return [
            MechanicBeat(
                id=beat_id,
                render="hidden",
                raw=block.raw_text.strip(),
                subtype="mechanic",
                source=source,
                provenance={"raw": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    # 6. Paragraph starting (OOC or //
    if text.startswith("(OOC") or text.startswith("//"):
        key = f"{chapter_id}-{text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, text, occurrence_index=occ_map[key])
        return [
            MetaBeat(
                id=beat_id,
                render="hidden",
                text=text,
                source=source,
                provenance={"text": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    # 7. Paragraph wholly wrapped in *...* or _..._ -> ThoughtBeat
    if (text.startswith("*") and text.endswith("*") and not text.startswith("**")) or (
        text.startswith("_") and text.endswith("_") and not text.startswith("__")
    ):
        inner_text = text[1:-1].strip()
        key = f"{chapter_id}-{inner_text}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, inner_text, occurrence_index=occ_map[key])
        # Find PC character if available
        pc = next((c for c in cast_known if c.is_pc), None)
        return [
            ThoughtBeat(
                id=beat_id,
                render="show",
                text=inner_text,
                speaker_id=pc.id if pc else None,
                source=source,
                provenance={"text": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    # 8. Paragraph containing quotes -> DialogueBeat
    if '"' in text or "“" in text or ("'" in text and '"' not in text):
        return parse_dialogue_paragraph(block, chapter_id, occ_map, source, cast_known)

    # 9. Image embed ![[x.png]] or ![](x.png)
    if block.kind == "image":
        img_match = re.search(r"!\[\[([^\]]+)\]\]", block.raw_text) or re.search(
            r"!\[([^\]]*)\]\(([^)]+)\)", block.raw_text
        )
        source_path = img_match.group(1) if img_match else "unknown.png"
        asset_id = slugify(Path(source_path).stem)
        key = f"{chapter_id}-{source_path}"
        occ_map[key] = occ_map.get(key, 0) + 1
        beat_id = make_beat_id(chapter_id, source_path, occurrence_index=occ_map[key])
        return [
            ImageBeat(
                id=beat_id,
                render="show",
                asset_id=asset_id,
                source_path=source_path,
                source=source,
                provenance={"source_path": "journal"},
                tags=block.tags,
                links=block.links,
            )
        ]

    # 10. Fallback NarrationBeat
    key = f"{chapter_id}-{text}"
    occ_map[key] = occ_map.get(key, 0) + 1
    beat_id = make_beat_id(chapter_id, text, occurrence_index=occ_map[key])
    return [
        NarrationBeat(
            id=beat_id,
            render="show",
            text=text,
            source=source,
            provenance={"text": "journal"},
            tags=block.tags,
            links=block.links,
        )
    ]
