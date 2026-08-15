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


def test_all_fixture_build_pipelines(fixtures_dir: Path):
    for vault_name in ("minimal", "empty", "adversarial"):
        vault_path = fixtures_dir / "vaults" / vault_name
        result = runner.invoke(
            app,
            ["build", str(vault_path), "--no-llm"],
        )
        assert result.exit_code == 0
        assert "Successfully built journal project" in result.output


def test_build_determinism(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "drowned-chapel"

    result1 = runner.invoke(app, ["build", str(vault_path), "--no-llm"])
    assert result1.exit_code == 0
    ir1 = Path("build/story.ir.json").read_text(encoding="utf-8")
    chars1 = Path("renpy/game/generated/00_characters.rpy").read_text(encoding="utf-8")
    index1 = Path("renpy/game/generated/02_index.rpy").read_text(encoding="utf-8")

    result2 = runner.invoke(app, ["build", str(vault_path), "--no-llm"])
    assert result2.exit_code == 0
    ir2 = Path("build/story.ir.json").read_text(encoding="utf-8")
    chars2 = Path("renpy/game/generated/00_characters.rpy").read_text(encoding="utf-8")
    index2 = Path("renpy/game/generated/02_index.rpy").read_text(encoding="utf-8")

    assert ir1 == ir2
    assert chars1 == chars2
    assert index1 == index2


def test_freeze_and_overrides_workflow(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "drowned-chapel"
    overrides_file = Path("overrides.jsonl")

    try:
        # 1. Initial build
        res = runner.invoke(app, ["build", str(vault_path), "--no-llm"])
        assert res.exit_code == 0

        # 2. Modify IR
        ir_path = Path("build/story.ir.json")
        ir_content = ir_path.read_text(encoding="utf-8")
        modified_ir = ir_content.replace(
            "We're not getting through that,", "Freeze test modified dialogue line."
        )
        assert modified_ir != ir_content
        ir_path.write_text(modified_ir, encoding="utf-8")

        # 3. Run freeze
        freeze_res = runner.invoke(app, ["freeze", str(ir_path)])
        assert freeze_res.exit_code == 0
        assert overrides_file.exists()
        overrides_content = overrides_file.read_text(encoding="utf-8")
        assert "Freeze test modified dialogue line." in overrides_content

        # 4. Rebuild from vault and verify override was applied
        rebuild_res = runner.invoke(app, ["build", str(vault_path), "--no-llm"])
        assert rebuild_res.exit_code == 0
        rebuilt_ir = ir_path.read_text(encoding="utf-8")
        assert "Freeze test modified dialogue line." in rebuilt_ir

        # 5. Prune overrides
        prune_res = runner.invoke(app, ["overrides", "prune"])
        assert prune_res.exit_code == 0
    finally:
        if overrides_file.exists():
            overrides_file.unlink()
