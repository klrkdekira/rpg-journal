"""Pydantic v2 models for the Intermediate Representation (IR).

This module is the normative contract for the IR.
"""

import hashlib
import json
import re
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field, field_validator, model_validator

ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


class SourceInfo(BaseModel):
    """File, line, or vault origin information."""

    file: str | None = None
    line: int | None = None
    vault: str | None = None
    file_count: int | None = None
    config_digest: str | None = None


class StoryInfo(BaseModel):
    """Top-level story metadata."""

    title: str
    author: str
    source: SourceInfo


class Character(BaseModel):
    """Character model."""

    id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    color: str = "#ffffff"
    portrait: str | None = None
    is_pc: bool = False
    description: str | None = None
    provenance: dict[str, str] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not ID_PATTERN.match(v):
            raise ValueError(f"Character ID '{v}' must match pattern '^[a-z][a-z0-9_]*$'.")
        return v

    @field_validator("color", mode="before")
    @classmethod
    def default_color(cls, v: Any, info: Any) -> str:
        if isinstance(v, str) and v.startswith("#"):
            return v
        char_id = info.data.get("id", "char")
        digest = hashlib.sha256(char_id.encode("utf-8")).hexdigest()
        # Derive stable RGB hex from hash
        r = (int(digest[:2], 16) % 128) + 127
        g = (int(digest[2:4], 16) % 128) + 127
        b = (int(digest[4:6], 16) % 128) + 127
        return f"#{r:02x}{g:02x}{b:02x}"


class Location(BaseModel):
    """Location model."""

    id: str
    name: str
    background: str | None = None
    prompt_hint: str | None = None
    provenance: dict[str, str] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not ID_PATTERN.match(v):
            raise ValueError(f"Location ID '{v}' must match pattern '^[a-z][a-z0-9_]*$'.")
        return v


class BeatBase(BaseModel):
    """Base fields shared by all beats."""

    id: str
    render: Literal["show", "aside", "hidden"] = "show"
    source: SourceInfo
    provenance: dict[str, str] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)


class NarrationBeat(BeatBase):
    """Narration beat."""

    type: Literal["narration"] = "narration"
    text: str


class DialogueBeat(BeatBase):
    """Dialogue beat."""

    type: Literal["dialogue"] = "dialogue"
    text: str
    speaker_id: str | None = None
    attribution_hint: str | None = None
    tone: str | None = None


class ThoughtBeat(BeatBase):
    """Thought beat."""

    type: Literal["thought"] = "thought"
    text: str
    speaker_id: str | None = None


class OracleBeat(BeatBase):
    """Oracle roll / query beat."""

    type: Literal["oracle"] = "oracle"
    raw: str
    question: str | None = None
    answer: str | None = None
    roll: int | None = None
    table: str | None = None


class MechanicBeat(BeatBase):
    """Mechanical roll or rule beat."""

    type: Literal["mechanic"] = "mechanic"
    raw: str
    subtype: str | None = None


class MetaBeat(BeatBase):
    """OOC comment or meta beat."""

    type: Literal["meta"] = "meta"
    text: str


class ImageBeat(BeatBase):
    """Inline image beat."""

    type: Literal["image"] = "image"
    asset_id: str
    source_path: str
    caption: str | None = None


Beat = Annotated[
    Union[
        NarrationBeat,
        DialogueBeat,
        ThoughtBeat,
        OracleBeat,
        MechanicBeat,
        MetaBeat,
        ImageBeat,
    ],
    Field(discriminator="type"),
]


class Scene(BaseModel):
    """Scene model."""

    id: str
    title: str | None = None
    location: str | None = None
    mood: str | None = None
    cast: list[str] = Field(default_factory=list)
    beats: list[Beat] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not ID_PATTERN.match(v):
            raise ValueError(f"Scene ID '{v}' must match pattern '^[a-z][a-z0-9_]*$'.")
        return v


class Chapter(BaseModel):
    """Chapter model."""

    id: str
    title: str
    order: int
    date: str | None = None
    source: SourceInfo
    frontmatter: dict[str, Any] = Field(default_factory=dict)
    scenes: list[Scene] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        if not ID_PATTERN.match(v):
            raise ValueError(f"Chapter ID '{v}' must match pattern '^[a-z][a-z0-9_]*$'.")
        return v


class IR(BaseModel):
    """Root Intermediate Representation (IR) model."""

    ir_version: Literal["1.0"] = "1.0"
    story: StoryInfo
    characters: list[Character] = Field(default_factory=list)
    locations: list[Location] = Field(default_factory=list)
    chapters: list[Chapter] = Field(default_factory=list)
    diagnostics: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_cross_references(self) -> "IR":
        """Validate character and location cross-references."""
        char_ids = {c.id for c in self.characters}
        loc_ids = {loc.id for loc in self.locations}

        for chapter in self.chapters:
            for scene in chapter.scenes:
                if scene.location and scene.location not in loc_ids:
                    raise ValueError(
                        f"Scene '{scene.id}' references unknown location '{scene.location}'."
                    )
                for char in scene.cast:
                    if char not in char_ids:
                        raise ValueError(
                            f"Scene '{scene.id}' cast references unknown character '{char}'."
                        )
                for beat in scene.beats:
                    if isinstance(beat, DialogueBeat) and beat.speaker_id:
                        if beat.speaker_id not in char_ids:
                            spk = beat.speaker_id
                            raise ValueError(
                                f"Dialogue beat '{beat.id}' references unknown speaker '{spk}'."
                            )
                    elif isinstance(beat, ThoughtBeat) and beat.speaker_id:
                        if beat.speaker_id not in char_ids:
                            spk = beat.speaker_id
                            raise ValueError(
                                f"Thought beat '{beat.id}' references unknown speaker '{spk}'."
                            )
        return self


def dump_ir_json(ir: IR) -> str:
    """Canonical JSON serializer for IR models per spec."""
    data = ir.model_dump(mode="json", by_alias=True, exclude_none=False)
    serialized = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
    return serialized + "\n"
