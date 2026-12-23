# env-guard

> 🌐 **English** | [O'zbekcha](README.uz.md)

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](#installation)

**Zero-dependency Python CLI** to validate `.env` files against `.env.example`, detect accidentally leaked secrets, and keep your environment templates in sync.

## Features

- **`env-guard check`** — Compares `.env` against `.env.example` and reports:
  - Missing required keys
  - Undocumented extra keys
  - Empty values & unfilled placeholders (`your_api_key_here`, `CHANGEME`, `<secret>`, `{{VAR}}`)
  - Duplicate keys & syntax errors
- **`env-guard scan`** — Scans `.env.example` (or custom files) for leaked real secrets (AWS, GitHub, Stripe, Slack, Google, OpenAI, Telegram, JWT, private keys, and high-entropy secret values) and verifies `.env` is ignored in `.gitignore`.
- **`env-guard sync`** — Generates or updates `.env.example` from `.env` while stripping sensitive values and preserving comments & layout.
- **`env-guard init`** — Safely bootstraps a local `.env` from `.env.example`.
- **CI-ready** — Supports `--strict`, `--json`, `--no-color`, `NO_COLOR`, and clean exit codes (`0` = pass, `1` = fail).

## Installation

Install from source (zero runtime dependencies):

```bash
git clone https://github.com/xolmirov/env-guard.git
cd env-guard
pip install -e .
```

Verify installation:

```bash
env-guard --version
```

## Quick Start

### 1. Validate `.env` against `.env.example`

```bash
env-guard check
```

Strict mode for CI (treats warnings as failures) or JSON output:

```bash
env-guard check --strict
env-guard check --json
```

### 2. Scan for leaked secrets & `.gitignore` safety

```bash
env-guard scan
env-guard scan .env.example .env.production.example
```

Detected values are automatically masked (e.g., `AKIA****MPLE`) so secrets are never exposed in CI logs.

### 3. Sync `.env` → `.env.example`

```bash
# Preview without writing
env-guard sync --dry-run

# Write .env.example with all values stripped
env-guard sync

# Keep non-sensitive defaults (PORT, HOST, DEBUG, NODE_ENV, etc.)
env-guard sync --keep-safe
```

### 4. Bootstrap `.env` for new developers

```bash
env-guard init
```

## GitHub Actions Integration

Add a quick security check to your CI workflow:

```yaml
- name: Check for leaked secrets in .env.example
  run: env-guard scan .env.example
```

## Development

Run the full test suite (uses Python's built-in `unittest`):

```bash
python -m unittest discover -s tests -v
```

## License

MIT © [LICENSE](LICENSE)
