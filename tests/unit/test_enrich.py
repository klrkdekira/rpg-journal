"""Unit tests for LLM enrichment runner and offline cache behavior."""

import dataclasses
import tempfile
from pathlib import Path

from rpg_journal.config import Config
from rpg_journal.enrich import enrich_ir
from rpg_journal.ir.models import IR


def test_enrich_offline_mode(fixtures_dir: Path):
    golden_file = fixtures_dir.parent / "golden" / "drowned-chapel.ir.json"
    ir = IR.model_validate_json(golden_file.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp_dir:
        cfg = Config()
        cfg = dataclasses.replace(cfg, enrich=dataclasses.replace(cfg.enrich, cache_dir=tmp_dir))

        # Running in offline mode without cache populated returns IR unchanged
        enriched = enrich_ir(ir, cfg, offline=True)
        assert len(enriched.chapters) == len(ir.chapters)
