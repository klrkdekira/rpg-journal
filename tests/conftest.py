"""pytest configuration and fixtures for rpg-journal."""

from pathlib import Path

import pytest

from rpg_journal.config import Config, load_config


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add custom command-line flags to pytest."""
    parser.addoption(
        "--update-golden",
        action="store_true",
        default=False,
        help="Update expected golden test files",
    )


@pytest.fixture
def update_golden(request: pytest.FixtureRequest) -> bool:
    """Fixture indicating whether golden files should be regenerated."""
    return request.config.getoption("--update-golden")


@pytest.fixture
def fixtures_dir() -> Path:
    """Return absolute path to tests/fixtures directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def test_config(fixtures_dir: Path) -> Config:
    """Return pinned test configuration from rpgj.test.toml."""
    return load_config(fixtures_dir / "rpgj.test.toml")
