"""Integration test for full rpgj build pipeline."""

import tempfile
from pathlib import Path

from typer.testing import CliRunner

from rpg_journal.cli import app

runner = CliRunner()


def test_full_rpgj_build_pipeline(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "drowned-chapel"

    with tempfile.TemporaryDirectory():
        # Run rpgj build tests/fixtures/vaults/drowned-chapel --no-llm
        result = runner.invoke(
            app,
            ["build", str(vault_path), "--no-llm"],
        )

        assert result.exit_code == 0
        assert "Successfully built journal project" in result.output

        # Verify generated files
        assert Path("build/story.ir.json").exists()
        assert Path("build/assets.manifest.json").exists()
        assert Path("renpy/game/generated/00_characters.rpy").exists()
        assert Path("renpy/game/generated/01_images.rpy").exists()
        assert Path("renpy/game/generated/02_index.rpy").exists()
        assert Path("renpy/game/generated/zz_entry.rpy").exists()


def test_fate_accelerated_build_pipeline(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "fate-accelerated"

    result = runner.invoke(
        app,
        ["build", str(vault_path), "--no-llm"],
    )

    assert result.exit_code == 0
    assert "Successfully built journal project" in result.output
