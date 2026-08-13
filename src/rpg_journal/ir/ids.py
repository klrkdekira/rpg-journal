"""ID generation algorithms for beats, scenes, chapters, and slugs.

Follows Section 5 of 03-IR-SPEC.md exactly.
"""

import hashlib
import re
import unicodedata

ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


def normalize_text(text: str) -> str:
    """Normalize text for beat ID generation per spec.

    Collapses whitespace, strips leading/trailing spaces, and normalizes Unicode to NFC.
    """
    nfc = unicodedata.normalize("NFC", text)
    collapsed = re.sub(r"\s+", " ", nfc)
    return collapsed.strip()


def make_beat_id(chapter_id: str, primary_text: str, occurrence_index: int = 1) -> str:
    """Generate a stable beat ID from chapter ID and primary text string.

    Format: {chapter_id}-{sha1(normalized_text)[:8]} (with -N suffix for duplicate occurrences).
    """
    norm = normalize_text(primary_text)
    digest = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:8]
    base_id = f"{chapter_id}-{digest}"
    if occurrence_index > 1:
        return f"{base_id}-{occurrence_index}"
    return base_id


def slugify(text: str) -> str:
    """Convert freeform string to a valid identifier slug ^[a-z][a-z0-9_]*$."""
    # Convert to lowercase
    s = text.lower()

    # Replace hyphens, spaces, and dots with underscores
    s = re.sub(r"[\s\-\.]+", "_", s)

    # Remove non-alphanumeric and non-underscore chars
    s = re.sub(r"[^a-z0-9_]", "", s)

    # Collapse multiple consecutive underscores
    s = re.sub(r"_+", "_", s).strip("_")

    if not s:
        s = "item"

    # Ensure it starts with a lowercase letter [a-z]
    if not s[0].isalpha():
        s = f"s_{s}"

    return s


def make_chapter_id(title_or_filename: str, session: int | None = None) -> str:
    """Generate a valid chapter ID ^[a-z][a-z0-9_]*$."""
    slug = slugify(title_or_filename)
    if session is not None:
        cid = f"s{session:02d}_{slug}"
    else:
        cid = slug

    if not ID_PATTERN.match(cid):
        cid = f"ch_{cid}"

    return cid


def make_scene_id(chapter_id: str, scene_index: int) -> str:
    """Generate a valid scene ID for a given chapter ID and 1-based scene index."""
    return f"{chapter_id}__sc{scene_index:02d}"
