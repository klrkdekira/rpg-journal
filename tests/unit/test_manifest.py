"""Unit tests for asset manifest generation."""

import tempfile
from pathlib import Path

from rpg_journal.assets.manifest import generate_asset_manifest
from rpg_journal.config import Config
from rpg_journal.ir.models import IR


def test_generate_asset_manifest(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        manifest = generate_asset_manifest(ir, game_dir, Config())

        assert manifest["manifest_version"] == "1.0"
        assert len(manifest["backgrounds"]) == 1
        assert manifest["backgrounds"][0]["id"] == "bg_drowned_chapel"
        assert manifest["backgrounds"][0]["status"] == "placeholder"

        assert len(manifest["sprites"]) == 2
        sprite_ids = [s["id"] for s in manifest["sprites"]]
        assert "kael" in sprite_ids
        assert "mira" in sprite_ids


def test_generate_asset_manifest_final_status(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        real_bg = game_dir / "images" / "bg" / "bg_drowned_chapel.png"
        real_bg.parent.mkdir(parents=True, exist_ok=True)
        real_bg.write_bytes(b"fake png data")

        manifest = generate_asset_manifest(ir, game_dir, Config())
        assert manifest["backgrounds"][0]["status"] == "final"
        assert manifest["backgrounds"][0]["expected_path"] == "images/bg/bg_drowned_chapel.png"


def test_generate_asset_manifest_inline_images(fixtures_dir: Path):
    from rpg_journal.assets.manifest import copy_inline_images, format_asset_summary
    from rpg_journal.errors import DiagnosticCollector
    from rpg_journal.ir.models import ImageBeat, SourceInfo

    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))
    ir.chapters[0].scenes[0].beats.append(
        ImageBeat(
            id="inline_beat_1",
            asset_id="chapel_sketch",
            source_path="attachments/chapel-sketch.png",
            source=SourceInfo(file="Sessions/test.md", line=10),
        )
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        collector = DiagnosticCollector()
        manifest = generate_asset_manifest(ir, game_dir, Config(), collector)

        assert len(manifest["inline_images"]) == 1
        assert manifest["inline_images"][0]["id"] == "chapel_sketch"
        assert manifest["inline_images"][0]["status"] == "missing"
        assert collector.has_warnings

        # Create source image in vault
        vault_dir = Path(tmp_dir) / "vault"
        src_img = vault_dir / "attachments" / "chapel-sketch.png"
        src_img.parent.mkdir(parents=True)
        # Create a small valid PNG
        from PIL import Image

        img = Image.new("RGB", (100, 100), color=(255, 0, 0))
        img.save(src_img, format="PNG")

        copied = copy_inline_images(ir, vault_dir, game_dir)
        assert len(copied) == 1
        assert copied[0].exists()

        manifest2 = generate_asset_manifest(ir, game_dir, Config())
        assert manifest2["inline_images"][0]["status"] == "present"

        summary = format_asset_summary(manifest2)
        assert "Assets:" in summary
        assert "backgrounds" in summary
        assert "inline" in summary
