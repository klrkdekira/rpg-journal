"""Unit tests for Ren'Py rendering pipeline."""

import tempfile
from pathlib import Path

from rpg_journal.config import Config
from rpg_journal.ir.models import IR
from rpg_journal.render.renpy import render_renpy_project


def test_render_renpy_project(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    raw_json = golden_file.read_text(encoding="utf-8")
    ir = IR.model_validate_json(raw_json)

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        out_dir = render_renpy_project(ir, game_dir, Config())

        assert out_dir.exists()
        assert (out_dir / "00_characters.rpy").exists()
        assert (out_dir / "01_images.rpy").exists()
        assert (out_dir / "02_index.rpy").exists()
        assert (out_dir / "zz_entry.rpy").exists()
        assert (out_dir / "s04_the_drowned_chapel.rpy").exists()

        # Check content of 00_characters.rpy
        chars_content = (out_dir / "00_characters.rpy").read_text(encoding="utf-8")
        assert "define c_kael = Character(" in chars_content
        assert "define c_mira = Character(" in chars_content
        assert "define c_oracle = Character(" in chars_content

        # Check chapter content
        ch_content = (out_dir / "s04_the_drowned_chapel.rpy").read_text(encoding="utf-8")
        assert "label s04_the_drowned_chapel:" in ch_content
        assert 'c_kael "We\'re not getting through that,"' in ch_content
        assert "if persistent.show_mechanics:" in ch_content
