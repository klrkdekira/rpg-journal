"""Typer CLI interface for rpg-journal."""

import os
from pathlib import Path
from typing import Annotated, Optional

import typer

from rpg_journal.config import Config, load_config
from rpg_journal.errors import ConfigError, DiagnosticCollector

app = typer.Typer(
    name="rpgj",
    help="Turn a solo-play RPG journal into a Ren'Py visual novel.",
    add_completion=False,
)

overrides_app = typer.Typer(help="Manage human overrides.")
app.add_typer(overrides_app, name="overrides")


class GlobalState:
    verbose: bool = False
    quiet: bool = False
    config_path: Optional[Path] = None
    no_color: bool = False
    config: Optional[Config] = None


state = GlobalState()


@app.callback()
def main(
    verbose: Annotated[bool, typer.Option("-v", "--verbose", help="Enable verbose output")] = False,
    quiet: Annotated[bool, typer.Option("-q", "--quiet", help="Suppress non-error output")] = False,
    config_path: Annotated[
        Optional[Path], typer.Option("--config", help="Path to config file")
    ] = None,
    no_color: Annotated[bool, typer.Option("--no-color", help="Disable colored output")] = False,
) -> None:
    """Global parameters for rpgj commands."""
    state.verbose = verbose
    state.quiet = quiet
    state.config_path = config_path
    state.no_color = no_color
    try:
        state.config = load_config(config_path)
    except ConfigError as e:
        if not quiet:
            typer.echo(f"Error loading config: {e}", err=True)
        raise typer.Exit(code=1) from e


@app.command()
def parse(
    vault: Annotated[Path, typer.Argument(help="Path to Obsidian journal vault")],
    output: Annotated[
        Optional[Path], typer.Option("-o", "--output", help="Output path for IR JSON")
    ] = None,
    no_overrides: Annotated[bool, typer.Option("--no-overrides", help="Skip overrides")] = False,
) -> None:
    """Parse Markdown journal vault into an intermediate representation (IR)."""
    from rpg_journal.ir.models import dump_ir_json
    from rpg_journal.ir.overrides import apply_overrides, load_overrides
    from rpg_journal.parse.vault import parse_vault

    collector = DiagnosticCollector()
    cfg = state.config or Config()

    try:
        ir = parse_vault(vault, cfg, collector)
    except Exception as e:
        if not state.quiet:
            typer.echo(f"Error parsing vault: {e}", err=True)
        raise typer.Exit(code=1) from e

    if not no_overrides:
        overrides_path = Path("overrides.jsonl")
        if overrides_path.exists():
            overrides = load_overrides(overrides_path)
            ir, _ = apply_overrides(ir, overrides, collector)

    if collector.has_errors:
        if not state.quiet:
            typer.echo(collector.format_all(), err=True)
        raise typer.Exit(code=1)

    out_path = output or Path(cfg.project.build) / "story.ir.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(dump_ir_json(ir), encoding="utf-8")

    if not state.quiet:
        typer.echo(f"Parsed vault '{vault}' -> '{out_path}'")


@app.command()
def enrich(
    ir: Annotated[Path, typer.Argument(help="Path to IR JSON file")],
    output: Annotated[
        Optional[Path], typer.Option("-o", "--output", help="Output path for enriched IR JSON")
    ] = None,
    tasks: Annotated[
        Optional[str],
        typer.Option("--tasks", help="Comma-separated list of enrichment tasks"),
    ] = None,
    offline: Annotated[
        bool, typer.Option("--offline", help="Fail on cache miss rather than calling LLM API")
    ] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Preview LLM changes without writing")
    ] = False,
    model: Annotated[Optional[str], typer.Option("--model", help="Override LLM model name")] = None,
) -> None:
    """Enrich IR with LLM speaker attribution, scene metadata, and polish."""
    from rpg_journal.enrich import enrich_ir
    from rpg_journal.ir.models import IR, dump_ir_json

    collector = DiagnosticCollector()
    cfg = state.config or Config()

    if model:
        import dataclasses

        cfg = dataclasses.replace(cfg, enrich=dataclasses.replace(cfg.enrich, model=model))

    try:
        ir_model = IR.model_validate_json(ir.read_text(encoding="utf-8"))
    except Exception as e:
        if not state.quiet:
            typer.echo(f"Error reading IR model '{ir}': {e}", err=True)
        raise typer.Exit(code=1) from e

    enriched = enrich_ir(ir_model, cfg, offline=offline, collector=collector)

    if not dry_run:
        out_path = output or ir
        out_path.write_text(dump_ir_json(enriched), encoding="utf-8")
        if not state.quiet:
            typer.echo(f"Enriched IR '{ir}' -> '{out_path}'")
    else:
        if not state.quiet:
            typer.echo(f"[DRY-RUN] Previewed enrichment for '{ir}'")


@app.command()
def render(
    ir: Annotated[Path, typer.Argument(help="Path to IR JSON file")],
    output: Annotated[
        Optional[Path],
        typer.Option("-o", "--output", help="Output directory for generated Ren'Py code"),
    ] = None,
) -> None:
    """Render IR JSON into Ren'Py script files."""
    from rpg_journal.ir.models import IR
    from rpg_journal.render.renpy import render_renpy_project

    cfg = state.config or Config()
    try:
        ir_model = IR.model_validate_json(ir.read_text(encoding="utf-8"))
    except Exception as e:
        if not state.quiet:
            typer.echo(f"Error reading IR model '{ir}': {e}", err=True)
        raise typer.Exit(code=1) from e

    game_dir = output or Path("renpy/game")
    out_dir = render_renpy_project(ir_model, game_dir, cfg)

    if not state.quiet:
        typer.echo(f"Rendered Ren'Py project '{ir}' -> '{out_dir}'")


@app.command()
def assets(
    ir: Annotated[Path, typer.Argument(help="Path to IR JSON file")],
    emit_placeholders: Annotated[
        bool, typer.Option("--emit-placeholders", help="Generate placeholder images")
    ] = False,
    output: Annotated[
        Optional[Path], typer.Option("-o", "--output", help="Output manifest path")
    ] = None,
) -> None:
    """Build asset manifest and generate placeholder PNGs."""
    import json

    from rpg_journal.assets.manifest import format_asset_summary, generate_asset_manifest
    from rpg_journal.assets.placeholders import generate_placeholders
    from rpg_journal.ir.models import IR

    collector = DiagnosticCollector()
    cfg = state.config or Config()
    try:
        ir_model = IR.model_validate_json(ir.read_text(encoding="utf-8"))
    except Exception as e:
        if not state.quiet:
            typer.echo(f"Error reading IR model '{ir}': {e}", err=True)
        raise typer.Exit(code=1) from e

    game_dir = Path("renpy/game")
    manifest = generate_asset_manifest(ir_model, game_dir, cfg, collector)

    manifest_path = output or Path(cfg.project.build) / "assets.manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    if not state.quiet:
        typer.echo(f"Wrote asset manifest to '{manifest_path}'")
        typer.echo(format_asset_summary(manifest))

    if emit_placeholders:
        created = generate_placeholders(manifest, game_dir)
        if not state.quiet:
            p_dir = game_dir / "images" / "placeholder"
            typer.echo(f"Generated {len(created)} placeholder image(s) under '{p_dir}'")


@app.command()
def build(
    vault: Annotated[Path, typer.Argument(help="Path to Obsidian journal vault")],
    no_llm: Annotated[bool, typer.Option("--no-llm", help="Skip LLM enrichment stage")] = False,
    offline: Annotated[
        bool, typer.Option("--offline", help="Run LLM enrichment offline using cache only")
    ] = False,
    emit_placeholders: Annotated[
        bool, typer.Option("--emit-placeholders", help="Generate placeholder images")
    ] = True,
) -> None:
    """Run full build pipeline: parse -> enrich -> assets -> render."""
    import json

    from rpg_journal.assets.manifest import (
        copy_inline_images,
        format_asset_summary,
        generate_asset_manifest,
    )
    from rpg_journal.assets.placeholders import generate_placeholders
    from rpg_journal.enrich import enrich_ir
    from rpg_journal.ir.models import dump_ir_json
    from rpg_journal.ir.overrides import apply_overrides, load_overrides
    from rpg_journal.parse.vault import parse_vault
    from rpg_journal.render.renpy import render_renpy_project

    collector = DiagnosticCollector()
    cfg = state.config or Config()

    # 1. Parse
    ir = parse_vault(vault, cfg, collector)

    # 2. Overrides
    overrides_path = Path("overrides.jsonl")
    if overrides_path.exists():
        overrides = load_overrides(overrides_path)
        ir, _ = apply_overrides(ir, overrides, collector)

    # 3. Enrich
    if not no_llm and cfg.enrich.enabled:
        ir = enrich_ir(ir, cfg, offline=offline, collector=collector)

    # Write IR
    build_dir = Path(cfg.project.build)
    build_dir.mkdir(parents=True, exist_ok=True)
    ir_path = build_dir / "story.ir.json"
    ir_path.write_text(dump_ir_json(ir), encoding="utf-8")

    # 4. Assets & Placeholders
    game_dir = Path("renpy/game")
    copy_inline_images(ir, vault, game_dir, collector)
    manifest = generate_asset_manifest(ir, game_dir, cfg, collector)
    manifest_path = build_dir / "assets.manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if emit_placeholders:
        generate_placeholders(manifest, game_dir)

    # 5. Render
    out_dir = render_renpy_project(ir, game_dir, cfg)

    if collector.has_errors:
        if not state.quiet:
            typer.echo(collector.format_all(), err=True)
        raise typer.Exit(code=1)

    if not state.quiet:
        typer.echo(f"Successfully built journal project from '{vault}' -> '{out_dir}'")
        typer.echo(format_asset_summary(manifest))


@app.command()
def freeze(
    ir: Annotated[Path, typer.Argument(help="Path to edited IR JSON file")],
) -> None:
    """Diff edited IR against vault re-parse and record deltas into overrides.jsonl."""
    import json

    from rpg_journal.ir.models import IR
    from rpg_journal.ir.overrides import diff_ir, load_overrides
    from rpg_journal.parse.vault import parse_vault

    cfg = state.config or Config()
    edited_ir = IR.model_validate_json(ir.read_text(encoding="utf-8"))

    vault_path_str = edited_ir.story.source.vault or "journal"
    clean_ir = parse_vault(Path(vault_path_str), cfg)

    deltas = diff_ir(clean_ir, edited_ir)
    overrides_path = Path("overrides.jsonl")

    existing = load_overrides(overrides_path) if overrides_path.exists() else []
    existing_keys = {(e.get("beat"), e.get("scope"), e.get("id")) for e in existing}

    added_count = 0
    with open(overrides_path, "a", encoding="utf-8") as f:
        for d in deltas:
            key = (d.get("beat"), d.get("scope"), d.get("id"))
            if key not in existing_keys:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
                added_count += 1

    if not state.quiet:
        typer.echo(f"Appended {added_count} override delta(s) to '{overrides_path}'")


@overrides_app.command("prune")
def overrides_prune() -> None:
    """Prune orphaned overrides from overrides.jsonl."""
    import json

    from rpg_journal.ir.overrides import apply_overrides, load_overrides, prune_overrides
    from rpg_journal.parse.vault import parse_vault

    cfg = state.config or Config()
    overrides_path = Path("overrides.jsonl")
    if not overrides_path.exists():
        if not state.quiet:
            typer.echo("No overrides.jsonl file found.")
        return

    overrides = load_overrides(overrides_path)
    # Re-parse vault to get clean IR
    clean_ir = parse_vault(Path("."), cfg)
    collector = DiagnosticCollector()

    _, orphans = apply_overrides(clean_ir, overrides, collector)
    pruned = prune_overrides(overrides, set(orphans))

    with open(overrides_path, "w", encoding="utf-8") as f:
        for entry in pruned:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    if not state.quiet:
        typer.echo(f"Pruned {len(orphans)} orphaned override(s) from '{overrides_path}'")


@app.command()
def lint() -> None:
    """Validate IR and run renpy lint on generated output."""
    import os
    import shutil
    import subprocess

    from rpg_journal.ir.models import IR

    cfg = state.config or Config()
    ir_path = Path(cfg.project.build) / "story.ir.json"

    if ir_path.exists():
        try:
            IR.model_validate_json(ir_path.read_text(encoding="utf-8"))
            if not state.quiet:
                typer.echo(f"IR validation passed: '{ir_path}'")
        except Exception as e:
            typer.echo(f"IR validation error: {e}", err=True)
            raise typer.Exit(code=1) from e

    renpy_sdk = os.getenv("RENPY_SDK")
    renpy_bin = None
    if renpy_sdk:
        sdk_path = Path(renpy_sdk)
        if sdk_path.is_dir():
            for candidate in ("renpy.sh", "renpy.exe", "renpy"):
                if (sdk_path / candidate).exists():
                    renpy_bin = str(sdk_path / candidate)
                    break
        elif sdk_path.is_file() or os.access(str(sdk_path), os.X_OK):
            renpy_bin = str(sdk_path)
    if not renpy_bin:
        renpy_bin = shutil.which("renpy.sh") or shutil.which("renpy")

    if renpy_bin:
        project_path = Path("renpy")
        if not state.quiet:
            typer.echo(f"Running Ren'Py SDK lint on '{project_path}'...")
        res = subprocess.run([renpy_bin, str(project_path), "lint", "--error-code"], check=False)
        if res.returncode != 0:
            raise typer.Exit(code=res.returncode)
    elif not state.quiet:
        typer.echo("Ren'Py SDK not configured in $RENPY_SDK (skipping renpy lint).")


@app.command()
def schema(
    output: Annotated[
        Optional[Path], typer.Option("-o", "--output", help="Output path for JSON Schema")
    ] = None,
) -> None:
    """Export JSON Schema for the IR model."""
    from rpg_journal.ir.schema import dump_ir_schema_json

    json_schema_str = dump_ir_schema_json()
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json_schema_str, encoding="utf-8")
        if not state.quiet:
            typer.echo(f"Exported IR JSON Schema to {output}")
    else:
        typer.echo(json_schema_str)


@app.command()
def doctor() -> None:
    """Check system configuration, Ren'Py SDK availability, and API key setup."""
    import shutil

    collector = DiagnosticCollector()

    # Check config
    cfg_file = state.config_path or Path("rpgj.toml")
    digest = state.config.config_digest[:8] if state.config else "N/A"
    if cfg_file.exists():
        typer.echo(f"Config file: {cfg_file} (digest: {digest})")
    else:
        typer.echo(f"Config file: {cfg_file} (using defaults)")

    # Check Ren'Py SDK
    renpy_sdk = os.environ.get("RENPY_SDK")
    renpy_bin = None
    if renpy_sdk:
        sdk_path = Path(renpy_sdk)
        if sdk_path.is_dir():
            for candidate in ("renpy.sh", "renpy.exe", "renpy"):
                if (sdk_path / candidate).exists():
                    renpy_bin = str(sdk_path / candidate)
                    break
        elif sdk_path.exists():
            renpy_bin = str(sdk_path)
    if not renpy_bin:
        renpy_bin = shutil.which("renpy.sh") or shutil.which("renpy")

    if renpy_bin:
        typer.echo(f"Ren'Py SDK: {renpy_bin} [OK]")
    elif renpy_sdk:
        collector.warning("W-DOCTOR-SDK", f"RENPY_SDK executable not found in: {renpy_sdk}")
        typer.echo(f"Ren'Py SDK: {renpy_sdk} [NOT FOUND]")
    else:
        collector.warning("W-DOCTOR-SDK", "RENPY_SDK environment variable is not set")
        typer.echo("Ren'Py SDK: Not configured ($RENPY_SDK is unset)")

    # Check OpenAI / Compatible API Key
    openai_key = os.environ.get("OPENAI_API_KEY")
    openai_base = os.environ.get("OPENAI_BASE_URL")
    if openai_key or openai_base:
        endpoint_info = f" (base_url: {openai_base})" if openai_base else ""
        typer.echo(f"OpenAI-compatible API: Configured{endpoint_info} [OK]")
    else:
        typer.echo(
            "OpenAI-compatible API: Not found "
            "(enrichment requires OPENAI_API_KEY / OPENAI_BASE_URL or offline mode)"
        )

    # Optional packages check
    try:
        import openai  # noqa: F401

        typer.echo("openai package: Installed [OK]")
    except ImportError:
        typer.echo("openai package: Not installed (install with `pip install -e .[llm]`)")

    if collector.has_errors:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
