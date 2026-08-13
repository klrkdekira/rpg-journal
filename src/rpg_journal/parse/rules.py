"""Pre-compilation and evaluation of user-configured mechanic rules."""

import re
from dataclasses import dataclass

from rpg_journal.config import ParseRuleConfig
from rpg_journal.errors import ConfigError


@dataclass(frozen=True)
class CompiledRule:
    pattern: re.Pattern[str]
    type: str
    render: str


def compile_rules(rules: tuple[ParseRuleConfig, ...]) -> list[CompiledRule]:
    """Pre-compile regex rules from configuration."""
    compiled = []
    for r in rules:
        try:
            pattern = re.compile(r.pattern, re.IGNORECASE)
            compiled.append(CompiledRule(pattern=pattern, type=r.type, render=r.render))
        except re.error as e:
            raise ConfigError(
                f"Invalid regex pattern '{r.pattern}' in parse.rules.mechanic: {e}"
            ) from e
    return compiled


def match_rules(text: str, rules: list[CompiledRule]) -> CompiledRule | None:
    """Evaluate text against compiled rules in order. First match wins."""
    for rule in rules:
        if rule.pattern.search(text):
            return rule
    return None
