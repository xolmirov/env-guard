"""Command-line interface for env-guard."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Sequence

from env_guard import __version__
from env_guard.checker import CheckReport, check_env_files
from env_guard.scanner import ScanReport, run_scan
from env_guard.syncer import init_env_from_example, sync_env_to_example


class Style:
    """Minimal ANSI color helper that respects NO_COLOR and non-TTY streams."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        if not self.enabled:
            return text
        return f"\033[{code}m{text}\033[0m"

    def red(self, text: str) -> str:
        return self._wrap("31", text)

    def green(self, text: str) -> str:
        return self._wrap("32", text)

    def yellow(self, text: str) -> str:
        return self._wrap("33", text)

    def cyan(self, text: str) -> str:
        return self._wrap("36", text)

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)


def _should_use_color(no_color_flag: bool) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR") is not None:
        return False
    return sys.stdout.isatty()


def _render_check_report(report: CheckReport, style: Style, strict: bool) -> None:
    print(style.bold(f"env-guard check: {report.env_path} vs {report.example_path}"))
    if not report.findings:
        print(style.green("  OK  All environment variables match and look valid."))
        return

    for finding in report.findings:
        loc = f":{finding.line_number}" if finding.line_number else ""
        if finding.severity == "error":
            badge = style.red("  ERR ")
        else:
            badge = style.yellow("  WARN")
        print(f"{badge} [{finding.code}] {finding.message}{style.dim(loc)}")

    summary = f"\nSummary: {len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    if report.passed(strict=strict):
        print(style.green(summary + " — PASSED"))
    else:
        print(style.red(summary + " — FAILED"))


def _render_scan_report(report: ScanReport, style: Style) -> None:
    files_label = ", ".join(str(p) for p in report.scanned_files) or "(no env files found)"
    print(style.bold(f"env-guard scan: {files_label}"))
    if not report.findings:
        print(style.green("  OK  No leaked secrets or .gitignore issues detected."))
        return

    for finding in report.findings:
        badge = style.red("  ERR ") if finding.severity == "error" else style.yellow("  WARN")
        loc = f" ({finding.file}:{finding.line_number})" if finding.line_number else f" ({finding.file})"
        print(f"{badge} [{finding.rule}] {finding.message}{style.dim(loc)}")

    if report.passed:
        print(style.green(f"\nSummary: {len(report.findings)} warning(s) — PASSED"))
    else:
        print(style.red(f"\nSummary: {len(report.findings)} issue(s) — FAILED"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="env-guard",
        description="Validate .env files, detect leaked secrets, and keep .env.example in sync.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output.")

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    # check
    check_p = subparsers.add_parser(
        "check",
        help="Validate .env against .env.example (missing, extra, empty, or placeholder keys).",
    )
    check_p.add_argument("--env", default=".env", help="Path to .env file (default: .env).")
    check_p.add_argument(
        "--example",
        default=".env.example",
        help="Path to .env.example file (default: .env.example).",
    )
    check_p.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings (extra keys, empty/placeholder values) as errors.",
    )
    check_p.add_argument(
        "--allow-empty",
        action="store_true",
        help="Do not warn on keys with empty values.",
    )
    check_p.add_argument("--json", action="store_true", help="Output report as JSON.")

    # scan
    scan_p = subparsers.add_parser(
        "scan",
        help="Scan template/example env files for leaked secrets and check .gitignore.",
    )
    scan_p.add_argument(
        "files",
        nargs="*",
        default=[".env.example"],
        help="Files to scan for secrets (default: .env.example).",
    )
    scan_p.add_argument(
        "--no-gitignore",
        action="store_true",
        help="Skip checking whether .env is listed in .gitignore.",
    )
    scan_p.add_argument(
        "--project-dir",
        default=".",
        help="Project root directory containing .gitignore (default: current directory).",
    )
    scan_p.add_argument("--json", action="store_true", help="Output report as JSON.")

    # sync
    sync_p = subparsers.add_parser(
        "sync",
        help="Generate or update .env.example from .env with secret values stripped.",
    )
    sync_p.add_argument("--env", default=".env", help="Source .env file (default: .env).")
    sync_p.add_argument(
        "--example",
        default=".env.example",
        help="Destination .env.example file (default: .env.example).",
    )
    sync_p.add_argument(
        "--keep-safe",
        action="store_true",
        help="Keep non-sensitive defaults like PORT, HOST, DEBUG, NODE_ENV.",
    )
    sync_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print generated content without writing to disk.",
    )

    # init
    init_p = subparsers.add_parser(
        "init",
        help="Create a local .env file from .env.example.",
    )
    init_p.add_argument(
        "--example",
        default=".env.example",
        help="Source .env.example file (default: .env.example).",
    )
    init_p.add_argument("--env", default=".env", help="Destination .env file (default: .env).")
    init_p.add_argument("--force", action="store_true", help="Overwrite existing .env file.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    style = Style(enabled=_should_use_color(args.no_color))

    if args.command == "check":
        report = check_env_files(
            args.env,
            args.example,
            allow_empty=args.allow_empty,
        )
        if args.json:
            print(json.dumps(report.to_dict(strict=args.strict), indent=2))
        else:
            _render_check_report(report, style, strict=args.strict)
        return 0 if report.passed(strict=args.strict) else 1

    if args.command == "scan":
        report = run_scan(
            [Path(f) for f in args.files],
            check_git=not args.no_gitignore,
            project_dir=args.project_dir,
        )
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            _render_scan_report(report, style)
        return 0 if report.passed else 1

    if args.command == "sync":
        try:
            result = sync_env_to_example(
                args.env,
                args.example,
                dry_run=args.dry_run,
                keep_safe_values=args.keep_safe,
            )
        except FileNotFoundError as exc:
            print(style.red(f"Error: {exc}"), file=sys.stderr)
            return 1

        if args.dry_run:
            print(result.content, end="")
        else:
            print(
                style.green(
                    f"Synced {result.keys_count} key(s) from {args.env} -> {result.output_path}"
                )
            )
        return 0

    if args.command == "init":
        try:
            created = init_env_from_example(args.example, args.env, force=args.force)
        except (FileNotFoundError, FileExistsError) as exc:
            print(style.red(f"Error: {exc}"), file=sys.stderr)
            return 1

        print(style.green(f"Created {created} from {args.example}"))
        return 0

    return 0
