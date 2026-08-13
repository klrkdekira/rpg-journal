"""Configuration loading, defaults, and hashing for rpg-journal."""

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore

from rpg_journal.errors import ConfigError


@dataclass(frozen=True)
class ProjectConfig:
    title: str = "Untitled RPG Journal"
    author: str = "Anonymous"
    vault: str = "journal"
    build: str = "build"
    renpy: str = "renpy"


@dataclass(frozen=True)
class ParseRuleConfig:
    pattern: str
    type: str
    render: str


@dataclass(frozen=True)
class ParseConfig:
    exclude: tuple[str, ...] = ("templates/**", ".obsidian/**", "**/README.md")
    order: str = "frontmatter"
    mechanic_rules: tuple[ParseRuleConfig, ...] = (
        ParseRuleConfig(
            pattern=r"^\s*>\s*(Oracle|Ask the Oracle)[:\s]", type="oracle", render="aside"
        ),
        ParseRuleConfig(
            pattern=r"\b(roll(ed)?|d100|d6|2d10|4dF)\b", type="mechanic", render="aside"
        ),
        ParseRuleConfig(pattern=r"^\s*-\s*\[[ x]\]", type="mechanic", render="hidden"),
        ParseRuleConfig(pattern=r"^\s*\(OOC[:\s]", type="meta", render="hidden"),
    )


@dataclass(frozen=True)
class EnrichConfig:
    enabled: bool = True
    model: str = "gpt-4o"
    base_url: str | None = None
    api_key: str | None = None
    tasks: tuple[str, ...] = ("cast", "attribute", "scene_meta")
    effort: str = "medium"
    cache_dir: str = ".cache/rpg-journal/enrich"


@dataclass(frozen=True)
class RenderConfig:
    mode: str = "adv"
    nvl_run_length: int = 4
    show_mechanics_default: bool = False


@dataclass(frozen=True)
class AssetsConfig:
    bg_size: tuple[int, int] = (1920, 1080)
    sprite_size: tuple[int, int] = (700, 1200)


@dataclass(frozen=True)
class Config:
    """Frozen config dataclass representing rpgj.toml."""

    project: ProjectConfig = field(default_factory=ProjectConfig)
    parse: ParseConfig = field(default_factory=ParseConfig)
    enrich: EnrichConfig = field(default_factory=EnrichConfig)
    render: RenderConfig = field(default_factory=RenderConfig)
    assets: AssetsConfig = field(default_factory=AssetsConfig)

    def to_dict(self) -> dict[str, Any]:
        """Convert config to dictionary representation."""
        return {
            "project": {
                "title": self.project.title,
                "author": self.project.author,
                "vault": self.project.vault,
                "build": self.project.build,
                "renpy": self.project.renpy,
            },
            "parse": {
                "exclude": list(self.parse.exclude),
                "order": self.parse.order,
                "rules": {
                    "mechanic": [
                        {"pattern": r.pattern, "type": r.type, "render": r.render}
                        for r in self.parse.mechanic_rules
                    ]
                },
            },
            "enrich": {
                "enabled": self.enrich.enabled,
                "model": self.enrich.model,
                "base_url": self.enrich.base_url,
                "tasks": list(self.enrich.tasks),
                "effort": self.enrich.effort,
            },
            "render": {
                "mode": self.render.mode,
                "nvl_run_length": self.render.nvl_run_length,
                "show_mechanics_default": self.render.show_mechanics_default,
            },
            "assets": {
                "bg_size": list(self.assets.bg_size),
                "sprite_size": list(self.assets.sprite_size),
            },
        }

    @property
    def config_digest(self) -> str:
        """Compute sha256 hex digest over canonical JSON representation of config."""
        canonical_json = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from specified TOML path or default rpgj.toml."""
    target_path = config_path or Path("rpgj.toml")
    if not target_path.exists():
        if config_path is not None:
            raise ConfigError(f"Specified configuration file does not exist: {config_path}")
        return Config()

    try:
        with open(target_path, "rb") as f:
            data = tomllib.load(f)
    except Exception as e:
        raise ConfigError(f"Failed to parse TOML configuration at {target_path}: {e}") from e

    project_data = data.get("project", {})
    project_cfg = ProjectConfig(
        title=project_data.get("title", "Untitled RPG Journal"),
        author=project_data.get("author", "Anonymous"),
        vault=project_data.get("vault", "journal"),
        build=project_data.get("build", "build"),
        renpy=project_data.get("renpy", "renpy"),
    )

    parse_data = data.get("parse", {})
    rules_data = parse_data.get("rules", {}).get("mechanic", [])
    if rules_data:
        mechanic_rules = tuple(
            ParseRuleConfig(
                pattern=r.get("pattern", ""),
                type=r.get("type", "mechanic"),
                render=r.get("render", "aside"),
            )
            for r in rules_data
        )
    else:
        mechanic_rules = ParseConfig().mechanic_rules

    parse_cfg = ParseConfig(
        exclude=tuple(parse_data.get("exclude", ["templates/**", ".obsidian/**", "**/README.md"])),
        order=parse_data.get("order", "frontmatter"),
        mechanic_rules=mechanic_rules,
    )

    enrich_data = data.get("enrich", {})
    enrich_cfg = EnrichConfig(
        enabled=enrich_data.get("enabled", True),
        model=enrich_data.get("model", "gpt-4o"),
        base_url=enrich_data.get("base_url"),
        tasks=tuple(enrich_data.get("tasks", ["cast", "attribute", "scene_meta"])),
        effort=enrich_data.get("effort", "medium"),
    )

    render_data = data.get("render", {})
    render_cfg = RenderConfig(
        mode=render_data.get("mode", "adv"),
        nvl_run_length=render_data.get("nvl_run_length", 4),
        show_mechanics_default=render_data.get("show_mechanics_default", False),
    )

    assets_data = data.get("assets", {})
    assets_cfg = AssetsConfig(
        bg_size=tuple(assets_data.get("bg_size", [1920, 1080])),  # type: ignore
        sprite_size=tuple(assets_data.get("sprite_size", [700, 1200])),  # type: ignore
    )

    return Config(
        project=project_cfg,
        parse=parse_cfg,
        enrich=enrich_cfg,
        render=render_cfg,
        assets=assets_cfg,
    )
