"""Parser for .env files with line-level diagnostics."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class EnvEntry:
    """A single parsed KEY=VALUE entry from an env file."""

    key: str
    value: str
    line_number: int
    raw_value: str
    exported: bool = False


@dataclass(frozen=True)
class ParseIssue:
    """A syntax or duplicate key issue found while parsing."""

    line_number: int
    message: str
    code: str  # "syntax_error" | "duplicate_key" | "invalid_key"


@dataclass
class ParsedEnvFile:
    """Result of parsing a .env file."""

    path: Path
    entries: dict[str, EnvEntry] = field(default_factory=dict)
    ordered_keys: list[str] = field(default_factory=list)
    issues: list[ParseIssue] = field(default_factory=list)


def _strip_inline_comment(value: str) -> str:
    """Remove unquoted inline comments (preceded by whitespace)."""
    for idx, ch in enumerate(value):
        if ch == "#" and idx > 0 and value[idx - 1].isspace():
            return value[:idx].rstrip()
    return value.strip()


def _parse_value(raw_value: str) -> str:
    """Unquote and clean a raw value from a .env line."""
    stripped = raw_value.strip()
    if not stripped:
        return ""

    quote = stripped[0]
    if quote in ('"', "'"):
        # Find matching closing quote (handling escaped quotes inside double quotes)
        escaped = False
        for idx in range(1, len(stripped)):
            ch = stripped[idx]
            if quote == '"' and ch == "\\" and not escaped:
                escaped = True
                continue
            if ch == quote and not escaped:
                inner = stripped[1:idx]
                if quote == '"':
                    inner = (
                        inner.replace("\\n", "\n")
                        .replace("\\r", "\r")
                        .replace("\\t", "\t")
                        .replace('\\"', '"')
                        .replace("\\\\", "\\")
                    )
                return inner
            escaped = False
        # Unclosed quote: return content after opening quote
        return stripped[1:]

    return _strip_inline_comment(stripped)


def parse_env_text(text: str, path: Path | str = "<memory>") -> ParsedEnvFile:
    """Parse .env content from a string."""
    result = ParsedEnvFile(path=Path(path))

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        exported = False
        if line.startswith("export ") or line.startswith("export\t"):
            exported = True
            line = line[6:].lstrip()

        if "=" not in line:
            result.issues.append(
                ParseIssue(
                    line_number=line_number,
                    message=f"Missing '=' in assignment: {raw_line.strip()!r}",
                    code="syntax_error",
                )
            )
            continue

        raw_key, raw_value = line.split("=", 1)
        key = raw_key.strip()

        if not KEY_PATTERN.match(key):
            result.issues.append(
                ParseIssue(
                    line_number=line_number,
                    message=f"Invalid environment variable name: {key!r}",
                    code="invalid_key",
                )
            )
            continue

        if key in result.entries:
            prev_line = result.entries[key].line_number
            result.issues.append(
                ParseIssue(
                    line_number=line_number,
                    message=f"Duplicate key '{key}' (previously defined on line {prev_line})",
                    code="duplicate_key",
                )
            )
        else:
            result.ordered_keys.append(key)

        value = _parse_value(raw_value)
        result.entries[key] = EnvEntry(
            key=key,
            value=value,
            line_number=line_number,
            raw_value=raw_value.strip(),
            exported=exported,
        )

    return result


def parse_env_file(path: Path | str) -> ParsedEnvFile:
    """Read and parse a .env file from disk."""
    file_path = Path(path)
    content = file_path.read_text(encoding="utf-8")
    return parse_env_text(content, path=file_path)
