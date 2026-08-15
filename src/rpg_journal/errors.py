"""Shared exception types and diagnostic reporting for rpg-journal."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


class RPGJournalError(Exception):
    """Base exception for rpg-journal application errors."""


class ConfigError(RPGJournalError):
    """Raised when configuration is invalid or missing required values."""


class SchemaError(RPGJournalError):
    """Raised when an IR or manifest schema validation fails."""


@dataclass(frozen=True)
class Diagnostic:
    """Structured diagnostic reporting for content and parsing issues."""

    file: Path | None
    line: int | None
    severity: Literal["error", "warning", "info"]
    code: str
    message: str

    def format(self) -> str:
        """Format the diagnostic into a human-readable string."""
        location_parts = []
        if self.file:
            location_parts.append(str(self.file))
        if self.line is not None:
            location_parts.append(f"L{self.line}")

        location = ":".join(location_parts) if location_parts else "<unknown>"
        sev_tag = self.severity.upper()
        return f"[{sev_tag}] {self.code} ({location}): {self.message}"


@dataclass
class DiagnosticCollector:
    """Collector for accumulating diagnostics during pipeline operations."""

    diagnostics: list[Diagnostic] = field(default_factory=list)

    def add(self, diagnostic: Diagnostic) -> None:
        """Add a diagnostic to the collection."""
        self.diagnostics.append(diagnostic)

    def error(
        self, code: str, message: str, file: Path | None = None, line: int | None = None
    ) -> Diagnostic:
        """Record an error diagnostic."""
        diag = Diagnostic(file=file, line=line, severity="error", code=code, message=message)
        self.add(diag)
        return diag

    def warning(
        self, code: str, message: str, file: Path | None = None, line: int | None = None
    ) -> Diagnostic:
        """Record a warning diagnostic."""
        diag = Diagnostic(file=file, line=line, severity="warning", code=code, message=message)
        self.add(diag)
        return diag

    def info(
        self, code: str, message: str, file: Path | None = None, line: int | None = None
    ) -> Diagnostic:
        """Record an info diagnostic."""
        diag = Diagnostic(file=file, line=line, severity="info", code=code, message=message)
        self.add(diag)
        return diag

    @property
    def has_errors(self) -> bool:
        """Return True if any error diagnostic has been recorded."""
        return any(d.severity == "error" for d in self.diagnostics)

    @property
    def has_warnings(self) -> bool:
        """Return True if any warning diagnostic has been recorded."""
        return any(d.severity == "warning" for d in self.diagnostics)

    @property
    def has_infos(self) -> bool:
        """Return True if any info diagnostic has been recorded."""
        return any(d.severity == "info" for d in self.diagnostics)

    @property
    def errors(self) -> list[Diagnostic]:
        """Return all error diagnostics."""
        return [d for d in self.diagnostics if d.severity == "error"]

    @property
    def warnings(self) -> list[Diagnostic]:
        """Return all warning diagnostics."""
        return [d for d in self.diagnostics if d.severity == "warning"]

    @property
    def infos(self) -> list[Diagnostic]:
        """Return all info diagnostics."""
        return [d for d in self.diagnostics if d.severity == "info"]

    def format_all(self) -> str:
        """Format all diagnostics into a newline-separated string."""
        return "\n".join(d.format() for d in self.diagnostics)
