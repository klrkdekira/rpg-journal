"""Placeholder image generation using Pillow.

Follows Section 2 of 06-ASSETS-SPEC.md.
"""

import colorsys
import hashlib
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def derive_hsl_color(asset_id: str) -> tuple[int, int, int]:
    """Derive deterministic RGB color from sha256(asset_id) using HSL (S=0.25, L=0.35)."""
    digest = hashlib.sha256(asset_id.encode("utf-8")).hexdigest()
    hue = (int(digest[:4], 16) % 360) / 360.0
    r, g, b = colorsys.hls_to_rgb(hue, 0.35, 0.25)
    return (int(r * 255), int(g * 255), int(b * 255))


def hex_to_rgba(hex_color: str, alpha: int = 180) -> tuple[int, int, int, int]:
    """Convert hex string '#rrggbb' to RGBA tuple."""
    hex_clean = hex_color.lstrip("#")
    if len(hex_clean) == 6:
        r = int(hex_clean[0:2], 16)
        g = int(hex_clean[2:4], 16)
        b = int(hex_clean[4:6], 16)
        return (r, g, b, alpha)
    return (200, 200, 200, alpha)


FONTS_DIR = Path(__file__).parent / "fonts"
BUNDLED_FONT = FONTS_DIR / "FiraSans-Regular.ttf"


def get_font(size: int = 24) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Load bundled font or fall back to Pillow default font."""
    if BUNDLED_FONT.exists():
        try:
            return ImageFont.truetype(str(BUNDLED_FONT), size)
        except Exception:
            pass
    return ImageFont.load_default()


def create_background_placeholder(item: dict[str, Any], output_path: Path) -> None:
    """Create background placeholder PNG image."""
    w, h = item.get("size", [1920, 1080])
    asset_id = item["id"]
    name = item.get("name", asset_id)

    bg_rgb = derive_hsl_color(asset_id)
    img = Image.new("RGB", (w, h), color=bg_rgb)
    draw = ImageDraw.Draw(img)

    # Inset border ~40px
    border_margin = 40
    border_color = (255, 255, 255, 120)
    draw.rectangle(
        [
            (border_margin, border_margin),
            (w - border_margin, h - border_margin),
        ],
        outline=border_color,
        width=3,
    )

    font_main = get_font(42)
    font_sub = get_font(24)

    # Centered text: Name and ID
    text_main = f"[PLACEHOLDER] {name}"
    text_sub = f"ID: {asset_id}"

    draw.text((w // 2, h // 2 - 30), text_main, fill=(255, 255, 255), anchor="mm", font=font_main)
    draw.text((w // 2, h // 2 + 30), text_sub, fill=(200, 200, 200), anchor="mm", font=font_sub)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG")


def create_sprite_placeholder(
    item: dict[str, Any], output_path: Path, color_hex: str = "#888888"
) -> None:
    """Create transparent sprite placeholder PNG image."""
    w, h = item.get("size", [700, 1200])
    asset_id = item["id"]
    name = item.get("name", asset_id)

    # RGBA transparent background
    img = Image.new("RGBA", (w, h), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded silhouette in upper/mid body
    fill_rgba = hex_to_rgba(color_hex, alpha=180)
    draw.ellipse([(150, 100), (550, 500)], fill=fill_rgba)  # Head
    draw.ellipse([(100, 400), (600, 1150)], fill=fill_rgba)  # Body

    font_name = get_font(36)
    font_sub = get_font(22)
    draw.text((w // 2, 240), name, fill=(255, 255, 255, 255), anchor="mm", font=font_name)
    draw.text((w // 2, 285), f"({asset_id})", fill=(220, 220, 220, 255), anchor="mm", font=font_sub)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="PNG")


def generate_placeholders(manifest: dict[str, Any], game_dir: Path) -> list[Path]:
    """Generate placeholder PNGs for all assets marked 'placeholder' in manifest."""
    placeholder_dir = game_dir / "images" / "placeholder"
    placeholder_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    for bg in manifest.get("backgrounds", []):
        if bg.get("status") == "placeholder":
            out_file = game_dir / bg["placeholder_path"]
            create_background_placeholder(bg, out_file)
            created.append(out_file)

    for sprite in manifest.get("sprites", []):
        if sprite.get("status") == "placeholder":
            out_file = game_dir / sprite["placeholder_path"]
            create_sprite_placeholder(sprite, out_file)
            created.append(out_file)

    return created
