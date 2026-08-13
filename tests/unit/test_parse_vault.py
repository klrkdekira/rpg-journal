"""Integration unit tests for parsing vault fixtures into IR."""

from pathlib import Path

from rpg_journal.config import Config
from rpg_journal.parse.vault import parse_vault


def test_parse_drowned_chapel_vault(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "drowned-chapel"
    cfg = Config()
    ir = parse_vault(vault_path, cfg)

    assert ir.story.title == "Untitled RPG Journal"
    assert len(ir.characters) == 2
    char_ids = {c.id for c in ir.characters}
    assert "kael" in char_ids
    assert "mira" in char_ids
    assert len(ir.chapters) == 2


def test_parse_fate_accelerated_vault(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "fate-accelerated"
    cfg = Config()
    ir = parse_vault(vault_path, cfg)

    assert len(ir.characters) == 2
    char_ids = {c.id for c in ir.characters}
    assert "val" in char_ids
    assert "jax" in char_ids
    assert len(ir.chapters) == 2


def test_parse_empty_vault(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "empty"
    cfg = Config()
    ir = parse_vault(vault_path, cfg)

    assert len(ir.chapters) == 0
    assert len(ir.characters) == 0


def test_parse_minimal_vault(fixtures_dir: Path):
    vault_path = fixtures_dir / "vaults" / "minimal"
    cfg = Config()
    ir = parse_vault(vault_path, cfg)

    assert len(ir.chapters) == 1
    assert len(ir.chapters[0].scenes[0].beats) == 1
