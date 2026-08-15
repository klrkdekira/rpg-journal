"""Unit tests for Ren'Py rendering pipeline."""

import tempfile
from pathlib import Path

from rpg_journal.config import Config, RenderConfig
from rpg_journal.ir.models import IR, ImageBeat, SourceInfo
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


def test_render_renpy_project_with_real_image(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    raw_json = golden_file.read_text(encoding="utf-8")
    ir = IR.model_validate_json(raw_json)

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        real_bg = game_dir / "images" / "bg" / "bg_drowned_chapel.png"
        real_bg.parent.mkdir(parents=True, exist_ok=True)
        real_bg.write_bytes(b"fake png data")

        out_dir = render_renpy_project(ir, game_dir, Config())
        img_content = (out_dir / "01_images.rpy").read_text(encoding="utf-8")
        assert 'image bg_drowned_chapel = "images/bg/bg_drowned_chapel.png"' in img_content


def test_render_scene_navigation_and_layout_state(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = render_renpy_project(ir, Path(tmp_dir) / "game", Config())
        chapter = (out_dir / "s04_the_drowned_chapel.rpy").read_text(encoding="utf-8")

        assert "label s04_the_drowned_chapel__sc01:" in chapter
        assert '$ current_chapter_id = "s04_the_drowned_chapel"' in chapter
        assert '$ current_scene_id = "s04_the_drowned_chapel__sc01"' in chapter
        assert "c_oracle" in chapter


def test_render_index_contains_shell_layout_defaults(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))
    config = Config(render=RenderConfig(show_mechanics_default=True))

    with tempfile.TemporaryDirectory() as tmp_dir:
        out_dir = render_renpy_project(ir, Path(tmp_dir) / "game", config)
        index = (out_dir / "02_index.rpy").read_text(encoding="utf-8")

        assert 'define rpgj_menu_background = "bg_drowned_chapel"' in index
        assert "define rpgj_show_mechanics_default = True" in index


def test_missing_inline_image_is_not_emitted(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))
    ir.chapters[0].scenes[0].beats.append(
        ImageBeat(
            id="inline_test",
            asset_id="cyber_key",
            source_path="attachments/cyber-key.png",
            source=SourceInfo(file="Sessions/test.md", line=1),
        )
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        game_dir = Path(tmp_dir) / "game"
        out_dir = render_renpy_project(ir, game_dir, Config())
        rendered = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("*.rpy"))

        assert "show cyber_key" not in rendered

        inline_path = game_dir / "images" / "inline" / "cyber_key.png"
        inline_path.parent.mkdir(parents=True)
        inline_path.write_bytes(b"fake png data")
        out_dir = render_renpy_project(ir, game_dir, Config())
        rendered = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("*.rpy"))

        assert 'image cyber_key = "images/inline/cyber_key.png"' in rendered
        assert "show cyber_key with dissolve" in rendered
