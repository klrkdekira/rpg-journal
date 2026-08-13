"""Content-addressed disk cache for LLM requests.

Follows Section 4 of 05-ENRICHMENT-SPEC.md.
"""

import hashlib
import json
from pathlib import Path
from typing import Any


def compute_cache_key(task_name: str, prompt_version: str, payload: str) -> str:
    """Compute deterministic SHA-256 cache key for an LLM prompt request."""
    combined = f"{task_name}:{prompt_version}:{payload}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


class EnrichCache:
    """Disk cache manager for LLM responses."""

    def __init__(self, cache_dir: Path | str = ".cache/rpg-journal/enrich"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        """Retrieve cached LLM response dict if it exists."""
        file_path = self._get_path(key)
        if file_path.exists():
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
                return data.get("response")
            except Exception:
                return None
        return None

    def set(self, key: str, response: dict[str, Any], model: str) -> None:
        """Store LLM response dict into cache."""
        file_path = self._get_path(key)
        data = {
            "key": key,
            "model": model,
            "response": response,
        }
        file_path.write_text(
            json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
