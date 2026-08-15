#!/usr/bin/env python3
"""Image Resizing Utility Script for rpg-journal.

Resizes images or directories of images to target sizes (e.g. 1920x1080 for backgrounds
or 700x1200 for character sprites) with high quality resampling and multiple fit modes.

Usage examples:
  # Resize a single background image using the 'bg' preset (1920x1080):
  python scripts/resize_images.py path/to/image.jpg --preset bg -o renpy/game/images/bg/

  # Resize a character sprite using the 'sprite' preset (700x1200) with transparency:
  python scripts/resize_images.py path/to/hero.png --preset sprite -o renpy/game/images/sprite/

  # Batch resize a whole folder of background images:
  python scripts/resize_images.py path/to/raw_bgs/ --preset bg -o renpy/game/images/bg/

  # Custom dimensions with contain fit mode (letterbox with black or transparent padding):
  python scripts/resize_images.py image.png --width 800 --height 600 --mode contain -o output/
"""

import argparse
import sys
from pathlib import Path
from typing import Literal

from PIL import Image, ImageOps

PRESETS = {
    "bg": (1920, 1080),
    "sprite": (700, 1200),
}

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def resize_image(
    input_path: Path,
    output_path: Path,
    target_width: int,
    target_height: int,
    mode: Literal["cover", "contain", "stretch"] = "cover",
    bg_color: str = "#00000000",
) -> None:
    """Resize a single image to target dimensions.

    Args:
        input_path: Path to source image.
        output_path: Destination path for resized image.
        target_width: Target width in pixels.
        target_height: Target height in pixels.
        mode: Resizing fit mode:
            - 'cover': Crop and scale to fill exact dimensions (no distortion).
            - 'contain': Scale to fit within bounds with padding.
            - 'stretch': Non-proportional forced resize.
        bg_color: Color for padding when using 'contain' mode.
    """
    with Image.open(input_path) as img:
        # Preserve RGBA if PNG or image has alpha channel
        has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
        target_mode = "RGBA" if has_alpha else "RGB"

        img = img.convert(target_mode)
        target_size = (target_width, target_height)

        if mode == "cover":
            # Crop & fill exact aspect ratio
            resample_filter = Image.Resampling.LANCZOS
            resized = ImageOps.fit(img, target_size, method=resample_filter, centering=(0.5, 0.5))
        elif mode == "contain":
            # Scale down/up maintaining aspect ratio, pad remaining space
            resample_filter = Image.Resampling.LANCZOS
            img.thumbnail(target_size, resample=resample_filter)

            # Create canvas
            fill = (0, 0, 0, 0) if has_alpha else (0, 0, 0)
            canvas = Image.new(target_mode, target_size, color=fill)

            # Center image on canvas
            offset_x = (target_width - img.width) // 2
            offset_y = (target_height - img.height) // 2
            canvas.paste(img, (offset_x, offset_y))
            resized = canvas
        elif mode == "stretch":
            # Force resize
            resample_filter = Image.Resampling.LANCZOS
            resized = img.resize(target_size, resample=resample_filter)
        else:
            raise ValueError(f"Unknown fit mode '{mode}'. Choose 'cover', 'contain', or 'stretch'.")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Save with optimization
        if output_path.suffix.lower() == ".png":
            resized.save(output_path, format="PNG", optimize=True)
        elif output_path.suffix.lower() in (".jpg", ".jpeg"):
            if resized.mode == "RGBA":
                resized = resized.convert("RGB")
            resized.save(output_path, format="JPEG", quality=92, optimize=True)
        else:
            resized.save(output_path, optimize=True)


def process_path(
    src_path: Path,
    out_dir: Path | None,
    target_width: int,
    target_height: int,
    mode: Literal["cover", "contain", "stretch"],
    overwrite: bool = False,
) -> int:
    """Process file or folder of images."""
    if not src_path.exists():
        print(f"Error: Source path '{src_path}' does not exist.", file=sys.stderr)
        return 1

    files_to_process: list[Path] = []
    if src_path.is_file():
        if src_path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files_to_process.append(src_path)
        else:
            print(f"Error: Unsupported image extension '{src_path.suffix}'.", file=sys.stderr)
            return 1
    elif src_path.is_dir():
        for ext in SUPPORTED_EXTENSIONS:
            files_to_process.extend(src_path.glob(f"*{ext}"))
            files_to_process.extend(src_path.glob(f"*{ext.upper()}"))

    if not files_to_process:
        print(f"No supported images found in '{src_path}'.", file=sys.stderr)
        return 0

    count = 0
    for file in sorted(files_to_process):
        if out_dir:
            dest_file = out_dir / file.name
        else:
            # Save alongside with _resized suffix if no output directory is specified
            dest_file = file.parent / f"{file.stem}_resized{file.suffix}"

        if dest_file.exists() and not overwrite and out_dir is None:
            dest_file = (
                file.parent / f"{file.stem}_resized_{target_width}x{target_height}{file.suffix}"
            )

        try:
            resize_image(file, dest_file, target_width, target_height, mode=mode)
            print(f"✓ Resized: {file.name} -> {dest_file} ({target_width}x{target_height})")
            count += 1
        except Exception as err:
            print(f"✗ Failed to resize {file.name}: {err}", file=sys.stderr)

    print(f"\nSuccessfully resized {count} image(s).")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Resize images or directories of images for rpg-journal."
    )
    parser.add_argument("input", type=Path, help="Input image file or directory")
    parser.add_argument(
        "-o", "--output", type=Path, default=None, help="Output directory or file path"
    )
    parser.add_argument(
        "-p",
        "--preset",
        choices=["bg", "sprite"],
        default=None,
        help="Use pre-configured target size preset (bg: 1920x1080, sprite: 700x1200)",
    )
    parser.add_argument("-w", "--width", type=int, default=None, help="Target width in pixels")
    parser.add_argument("-H", "--height", type=int, default=None, help="Target height in pixels")
    parser.add_argument(
        "-m",
        "--mode",
        choices=["cover", "contain", "stretch"],
        default="cover",
        help="Fit mode: 'cover' (crop to fill), 'contain' (pad to fit), 'stretch' (force size)",
    )
    parser.add_argument(
        "-f", "--force", action="store_true", help="Overwrite existing output files"
    )

    args = parser.parse_args()

    # Determine dimensions
    if args.preset:
        width, height = PRESETS[args.preset]
    elif args.width and args.height:
        width, height = args.width, args.height
    else:
        parser.error("Must specify either --preset [bg|sprite] or both --width and --height.")

    sys.exit(
        process_path(
            src_path=args.input,
            out_dir=args.output,
            target_width=width,
            target_height=height,
            mode=args.mode,
            overwrite=args.force,
        )
    )


if __name__ == "__main__":
    main()
