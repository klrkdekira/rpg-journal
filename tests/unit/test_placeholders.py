"""Unit tests for placeholder PNG generation."""

import tempfile
from pathlib import Path

from PIL import Image

from rpg_journal.assets.manifest import generate_asset_manifest
from rpg_journal.assets.placeholders import generate_placeholders
from rpg_journal.config import Config
from rpg_journal.ir.models import IR


def test_generate_placeholders(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        manifest = generate_asset_manifest(ir, game_dir, Config())
        created = generate_placeholders(manifest, game_dir)

        assert len(created) == 3  # 1 background + 2 sprites

        bg_path = game_dir / "images" / "placeholder" / "bg_drowned_chapel.png"
        assert bg_path.exists()
        with Image.open(bg_path) as img:
            assert img.size == (1920, 1080)
            assert img.mode == "RGB"

        sprite_path = game_dir / "images" / "placeholder" / "sprite_kael.png"
        assert sprite_path.exists()
        with Image.open(sprite_path) as img:
            assert img.size == (700, 1200)
            assert img.mode == "RGBA"
