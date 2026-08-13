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
