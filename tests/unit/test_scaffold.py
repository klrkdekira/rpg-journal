"""Unit tests for WP-0 scaffold modules (config, errors, cli)."""

from pathlib import Path

from typer.testing import CliRunner

from rpg_journal.cli import app
from rpg_journal.config import Config, load_config
from rpg_journal.errors import Diagnostic, DiagnosticCollector

runner = CliRunner()


def test_config_defaults():
    config = Config()
    assert config.project.title == "Untitled RPG Journal"
    assert config.parse.order == "frontmatter"
    assert len(config.config_digest) == 64


def test_config_load(fixtures_dir: Path):
    test_toml = fixtures_dir / "rpgj.test.toml"
    config = load_config(test_toml)
    assert config.project.title == "Test RPG Journal"
    assert config.project.author == "Test Author"


def test_diagnostic_formatting():
    diag = Diagnostic(
        file=Path("journal/01.md"),
        line=12,
        severity="error",
        code="E-TEST",
        message="Test message",
    )
    assert diag.format() == "[ERROR] E-TEST (journal/01.md:L12): Test message"


def test_diagnostic_collector():
    collector = DiagnosticCollector()
    collector.error("E-01", "Error message")
    collector.warning("W-01", "Warning message")
    collector.info("I-01", "Info message")

    assert collector.has_errors is True
    assert len(collector.errors) == 1
    assert len(collector.warnings) == 1
    assert len(collector.infos) == 1
    assert "E-01" in collector.format_all()


def test_cli_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Turn a solo-play RPG journal into a Ren'Py visual novel" in result.output
    assert "parse" in result.output
    assert "enrich" in result.output
    assert "render" in result.output
    assert "assets" in result.output
    assert "build" in result.output
    assert "freeze" in result.output
    assert "overrides" in result.output
    assert "doctor" in result.output


def test_cli_doctor():
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "Config file:" in result.output
