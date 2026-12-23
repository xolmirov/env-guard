"""Validation logic comparing .env against .env.example."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from env_guard.parser import ParsedEnvFile, parse_env_file

PLACEHOLDER_PATTERNS = [
    re.compile(r"^your[_-].*", re.IGNORECASE),
    re.compile(r"^replace[_-]?me$", re.IGNORECASE),
    re.compile(r"^change[_-]?me$", re.IGNORECASE),
    re.compile(r"^todo$", re.IGNORECASE),
    re.compile(r"^fixme$", re.IGNORECASE),
    re.compile(r"^xxx+$", re.IGNORECASE),
    re.compile(r"^<[^<>]+>$"),
    re.compile(r"^\{\{[^{}]+\}\}$"),
    re.compile(r"^example[_-]?(key|token|secret|password)$", re.IGNORECASE),
]


@dataclass(frozen=True)
class CheckFinding:
    """A single validation finding."""

    severity: str  # "error" | "warning"
    code: str
    message: str
    key: str | None = None
    line_number: int | None = None
    file: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "key": self.key,
            "line_number": self.line_number,
            "file": self.file,
        }


@dataclass
class CheckReport:
    """Aggregated validation results."""

    env_path: Path
    example_path: Path
    findings: list[CheckFinding] = field(default_factory=list)

    @property
    def errors(self) -> list[CheckFinding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[CheckFinding]:
        return [f for f in self.findings if f.severity == "warning"]

    def passed(self, strict: bool = False) -> bool:
        if self.errors:
            return False
        if strict and self.warnings:
            return False
        return True

    def to_dict(self, strict: bool = False) -> dict[str, object]:
        return {
            "env_file": str(self.env_path),
            "example_file": str(self.example_path),
            "passed": self.passed(strict=strict),
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "findings": [f.to_dict() for f in self.findings],
        }


def is_placeholder(value: str) -> bool:
    """Return True if value looks like an unfilled template placeholder."""
    stripped = value.strip()
    if not stripped:
        return False
    return any(pattern.match(stripped) for pattern in PLACEHOLDER_PATTERNS)


def _collect_parse_issues(parsed: ParsedEnvFile, findings: list[CheckFinding]) -> None:
    for issue in parsed.issues:
        severity = "error" if issue.code in ("syntax_error", "invalid_key") else "warning"
        findings.append(
            CheckFinding(
                severity=severity,
                code=issue.code,
                message=issue.message,
                line_number=issue.line_number,
                file=str(parsed.path),
            )
        )


def check_env_files(
    env_path: Path | str,
    example_path: Path | str,
    *,
    allow_empty: bool = False,
) -> CheckReport:
    """Compare .env against .env.example and report all discrepancies."""
    env_file = Path(env_path)
    example_file = Path(example_path)
    report = CheckReport(env_path=env_file, example_path=example_file)

    if not example_file.exists():
        report.findings.append(
            CheckFinding(
                severity="error",
                code="missing_example_file",
                message=f"Example file not found: {example_file}",
                file=str(example_file),
            )
        )
        return report

    if not env_file.exists():
        report.findings.append(
            CheckFinding(
                severity="error",
                code="missing_env_file",
                message=f"Environment file not found: {env_file}. Run 'env-guard init' to create it.",
                file=str(env_file),
            )
        )
        return report

    parsed_example = parse_env_file(example_file)
    parsed_env = parse_env_file(env_file)

    _collect_parse_issues(parsed_example, report.findings)
    _collect_parse_issues(parsed_env, report.findings)

    # 1. Keys required by .env.example but missing from .env
    for key in parsed_example.ordered_keys:
        if key not in parsed_env.entries:
            ex_entry = parsed_example.entries[key]
            report.findings.append(
                CheckFinding(
                    severity="error",
                    code="missing_key",
                    key=key,
                    line_number=ex_entry.line_number,
                    file=str(env_file),
                    message=f"Missing required key '{key}' (defined in {example_file.name}:{ex_entry.line_number})",
                )
            )

    # 2. Keys present in .env but undocumented in .env.example
    for key in parsed_env.ordered_keys:
        entry = parsed_env.entries[key]
        if key not in parsed_example.entries:
            report.findings.append(
                CheckFinding(
                    severity="warning",
                    code="extra_key",
                    key=key,
                    line_number=entry.line_number,
                    file=str(env_file),
                    message=f"Undocumented key '{key}' is not listed in {example_file.name}",
                )
            )

        # 3. Empty values
        if not allow_empty and entry.value == "":
            report.findings.append(
                CheckFinding(
                    severity="warning",
                    code="empty_value",
                    key=key,
                    line_number=entry.line_number,
                    file=str(env_file),
                    message=f"Key '{key}' has an empty value",
                )
            )
        # 4. Placeholder values left unchanged
        elif is_placeholder(entry.value):
            report.findings.append(
                CheckFinding(
                    severity="warning",
                    code="placeholder_value",
                    key=key,
                    line_number=entry.line_number,
                    file=str(env_file),
                    message=f"Key '{key}' still uses a placeholder value ({entry.value!r})",
                )
            )

    return report
