"""Sync .env -> .env.example safely and initialize .env from .env.example."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from env_guard.parser import KEY_PATTERN, _parse_value
from env_guard.scanner import is_sensitive_key

SAFE_PUBLIC_KEYS = {
    "PORT",
    "HOST",
    "DEBUG",
    "NODE_ENV",
    "APP_ENV",
    "ENVIRONMENT",
    "LOG_LEVEL",
    "TZ",
    "TIMEZONE",
}


@dataclass(frozen=True)
class SyncResult:
    """Result of syncing .env to .env.example."""

    content: str
    keys_count: int
    written: bool
    output_path: Path


def generate_example_content(env_text: str, *, keep_safe_values: bool = False) -> tuple[str, int]:
    """Strip secret values from .env text while preserving comments and layout."""
    out_lines: list[str] = []
    keys_count = 0

    for raw_line in env_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            out_lines.append(raw_line)
            continue

        prefix = ""
        body = stripped
        if body.startswith("export ") or body.startswith("export\t"):
            prefix = "export "
            body = body[6:].lstrip()

        if "=" not in body:
            out_lines.append(raw_line)
            continue

        raw_key, raw_val = body.split("=", 1)
        key = raw_key.strip()
        if not KEY_PATTERN.match(key):
            out_lines.append(raw_line)
            continue

        keys_count += 1
        if keep_safe_values and key.upper() in SAFE_PUBLIC_KEYS and not is_sensitive_key(key):
            cleaned_val = _parse_value(raw_val)
            out_lines.append(f"{prefix}{key}={cleaned_val}")
        else:
            out_lines.append(f"{prefix}{key}=")

    content = "\n".join(out_lines)
    if env_text.endswith("\n") or content:
        content += "\n"
    return content, keys_count


def sync_env_to_example(
    env_path: Path | str,
    example_path: Path | str,
    *,
    dry_run: bool = False,
    keep_safe_values: bool = False,
) -> SyncResult:
    """Generate .env.example from .env without leaking secrets."""
    source = Path(env_path)
    target = Path(example_path)
    if not source.exists():
        raise FileNotFoundError(f"Source file not found: {source}")

    env_text = source.read_text(encoding="utf-8")
    content, keys_count = generate_example_content(env_text, keep_safe_values=keep_safe_values)

    if not dry_run:
        target.write_text(content, encoding="utf-8")

    return SyncResult(
        content=content,
        keys_count=keys_count,
        written=not dry_run,
        output_path=target,
    )


def init_env_from_example(
    example_path: Path | str,
    env_path: Path | str,
    *,
    force: bool = False,
) -> Path:
    """Create .env by copying .env.example (refuses to overwrite unless force=True)."""
    source = Path(example_path)
    target = Path(env_path)

    if not source.exists():
        raise FileNotFoundError(f"Example file not found: {source}")
    if target.exists() and not force:
        raise FileExistsError(f"Target file already exists: {target}. Use --force to overwrite.")

    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return target
