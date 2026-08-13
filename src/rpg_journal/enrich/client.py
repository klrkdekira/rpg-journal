"""Lazy OpenAI client initialization."""

import os
from typing import Any

from rpg_journal.config import Config
from rpg_journal.errors import ConfigError


def get_openai_client(config: Config) -> Any:
    """Lazily import and initialize OpenAI client."""
    try:
        import openai
    except ImportError as e:
        raise ConfigError(
            "The 'openai' package is required for LLM enrichment. "
            "Install it via `pip install rpg-journal[llm]` or `pip install openai`."
        ) from e

    api_key = config.enrich.api_key or os.getenv("OPENAI_API_KEY")
    base_url = config.enrich.base_url or os.getenv("OPENAI_BASE_URL")

    if not api_key:
        api_key = "dummy-key-for-local-endpoint"

    return openai.OpenAI(api_key=api_key, base_url=base_url)
