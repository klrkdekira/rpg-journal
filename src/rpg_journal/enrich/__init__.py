"""LLM enrichment module.

All OpenAI SDK imports are lazy and scoped to this module.
"""

from rpg_journal.enrich.runner import enrich_ir

__all__ = ["enrich_ir"]
