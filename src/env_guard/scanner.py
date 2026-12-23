"""Secret leak scanner and .gitignore safety checker."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from env_guard.checker import is_placeholder
from env_guard.parser import parse_env_file

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("Stripe Live Secret Key", re.compile(r"\bsk_live_[0-9A-Za-z]{20,}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("OpenAI / API Secret Key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("Telegram Bot Token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")),
    ("Private Key Header", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("JWT Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]

SENSITIVE_KEY_HINTS = (
    "SECRET",
    "TOKEN",
    "PASSWORD",
    "PASSWD",
    "API_KEY",
    "APIKEY",
    "PRIVATE_KEY",
    "ACCESS_KEY",
    "AUTH_KEY",
    "CLIENT_SECRET",
    "DATABASE_URL",
    "DB_PASS",
)

SAFE_DEFAULT_VALUES = {
    "true",
    "false",
    "0",
    "1",
    "localhost",
    "127.0.0.1",
    "development",
    "production",
    "staging",
    "test",
    "debug",
    "info",
    "warn",
    "error",
}


@dataclass(frozen=True)
class ScanFinding:
    """A security finding detected during scanning."""

    severity: str  # "error" | "warning"
    rule: str
    message: str
    file: str
    key: str | None = None
    line_number: int | None = None
    masked_value: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "severity": self.severity,
            "rule": self.rule,
            "message": self.message,
            "file": self.file,
            "key": self.key,
            "line_number": self.line_number,
            "masked_value": self.masked_value,
        }


@dataclass
class ScanReport:
    """Aggregated security scan results."""

    scanned_files: list[Path] = field(default_factory=list)
    findings: list[ScanFinding] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not any(f.severity == "error" for f in self.findings)

    def to_dict(self) -> dict[str, object]:
        return {
            "scanned_files": [str(p) for p in self.scanned_files],
            "passed": self.passed,
            "finding_count": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
        }


def mask_secret(value: str) -> str:
    """Mask a secret value so it is safe to display in logs."""
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}****{value[-4:]}"


def shannon_entropy(value: str) -> float:
    """Calculate Shannon entropy (bits per character) of a string."""
    if not value:
        return 0.0
    length = len(value)
    counts: dict[str, int] = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def is_sensitive_key(key: str) -> bool:
    """Return True if the environment variable name suggests a secret."""
    upper = key.upper()
    return any(hint in upper for hint in SENSITIVE_KEY_HINTS)


def check_gitignore(project_dir: Path | str = ".") -> list[ScanFinding]:
    """Verify that .env is listed in .gitignore."""
    root = Path(project_dir)
    gitignore = root / ".gitignore"
    findings: list[ScanFinding] = []

    if not gitignore.exists():
        findings.append(
            ScanFinding(
                severity="warning",
                rule="missing_gitignore",
                file=str(gitignore),
                message="No .gitignore file found. Make sure '.env' is never committed to git.",
            )
        )
        return findings

    lines = [
        line.strip()
        for line in gitignore.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    ignore_patterns = {".env", "/.env", "*.env", ".env*", ".env.*", "**/.env"}
    is_ignored = any(line in ignore_patterns for line in lines)

    if not is_ignored:
        findings.append(
            ScanFinding(
                severity="error",
                rule="env_not_gitignored",
                file=str(gitignore),
                message="'.env' is not ignored in .gitignore. Add '.env' to prevent leaking secrets.",
            )
        )

    return findings


def scan_env_file(path: Path | str) -> list[ScanFinding]:
    """Scan a single env file (such as .env.example) for real leaked secrets."""
    file_path = Path(path)
    findings: list[ScanFinding] = []
    if not file_path.exists():
        return findings

    parsed = parse_env_file(file_path)
    for key in parsed.ordered_keys:
        entry = parsed.entries[key]
        value = entry.value.strip()
        if not value or is_placeholder(value) or value.lower() in SAFE_DEFAULT_VALUES:
            continue

        matched_pattern = False
        for rule_name, pattern in SECRET_PATTERNS:
            if pattern.search(value):
                matched_pattern = True
                findings.append(
                    ScanFinding(
                        severity="error",
                        rule=rule_name,
                        file=str(file_path),
                        key=key,
                        line_number=entry.line_number,
                        masked_value=mask_secret(value),
                        message=f"Potential {rule_name} leaked in '{key}' ({mask_secret(value)})",
                    )
                )
                break

        if not matched_pattern and is_sensitive_key(key):
            # Flag high-entropy values assigned to sensitive keys in example/template files
            if len(value) >= 16 and shannon_entropy(value) >= 3.5:
                findings.append(
                    ScanFinding(
                        severity="error",
                        rule="high_entropy_secret",
                        file=str(file_path),
                        key=key,
                        line_number=entry.line_number,
                        masked_value=mask_secret(value),
                        message=f"High-entropy value on sensitive key '{key}' ({mask_secret(value)})",
                    )
                )

    return findings


def run_scan(
    files: list[Path | str],
    *,
    check_git: bool = True,
    project_dir: Path | str = ".",
) -> ScanReport:
    """Run secret leak scan across files and optionally check .gitignore."""
    report = ScanReport()
    for file_item in files:
        p = Path(file_item)
        if p.exists():
            report.scanned_files.append(p)
            report.findings.extend(scan_env_file(p))

    if check_git:
        report.findings.extend(check_gitignore(project_dir))

    return report
