# Ship Gate

> No repo is "done" until every applicable line is checked.
> Copy this into your repo root. Check items off per-release.

**Tags:** `[all]` every repo · `[npm]` `[pypi]` `[vsix]` `[desktop]` `[container]` published artifacts · `[mcp]` MCP servers · `[cli]` CLI tools

**Release:** v1.3.5 — 2026-12-02. Comprehensive Python `1.3.x` hardening and visual/accessibility polish: mid-event `pending_event` & partial `minted_initial` save round-trip (200-seed RNG oracle preserved), streaming Ollama deadline/size guards, POSIX voice subprocess cleanup, TUI `#overlays` compositor & `EventBar`/`Footer` layout fixes, `trail status` multi-width + light-terminal + `NO_COLOR` parity, brand `favicon.svg` + light/dark Starlight ember/parchment handbook theme, workflow least-privilege + 4-manifest lockstep enforcement, and `1,263` passing tests. Hatchling stays `<1.27`.

---

## A. Security Baseline

- [x] `[all]` SECURITY.md exists (report email, supported versions, response timeline) (2026-12-02) — report email + 72h ack / 30d resolve timeline + supported 1.3.x maintenance table (`docs/LEGACY-PYTHON.md`)
- [x] `[all]` README includes threat model paragraph (data touched, data NOT touched, permissions required) (2026-12-02) — README "Security" section: no telemetry/accounts, Testnet-only, links to SECURITY.md (GM on by default via local Ollama, `--gm-off` to disable; XRPL off until `trail ledger enable`; voice opt-in via `--voice`)
- [x] `[all]` No secrets, tokens, or credentials in source or diagnostics output (2026-12-02) — only synthetic test-fixture seeds; real wallet/issuer seeds live in gitignored `.trail/secrets.json` written atomically with `0600` permissions, never committed or echoed
- [x] `[all]` No telemetry by default — state it explicitly even if obvious (2026-12-02) — stated in README + SECURITY.md; verified zero analytics/sentry/posthog/phone-home or cloud LLM endpoints

### Default safety posture

- [x] `[cli|mcp|desktop]` Dangerous actions (kill, delete, restart) require explicit `--allow-*` flag (2026-12-02) — starting a new CLI run over an existing save requires interactive confirmation; XRPL stays off until `trail ledger enable` and enforces a hard Testnet-only guard
- [x] `[cli|mcp|desktop]` File operations constrained to known directories (2026-12-02) — all save, secrets, and postcard writes confined to `.trail/` with run_id sanitization, atomic temp-file replacement, and automatic `*.corrupt-<ts>` quarantine on damaged `run.json` or `secrets.json` before refusal/rewrite
- [ ] `[mcp]` SKIP: not an MCP server (Typer/Textual CLI survival game)
- [ ] `[mcp]` SKIP: not an MCP server

## B. Error Handling

- [x] `[all]` Errors follow the Structured Error Shape: `code`, `message`, `hint`, `cause?`, `retryable?` (2026-12-02) — user-facing failures emit a clear message + actionable `hint:` (`_network_hint()`, Ollama reachability/model pull hints, `ERR_BAD_ADDRESS` classic-address hint)
- [x] `[cli]` Exit codes: 0 ok · 1 user error · 2 runtime error · 3 partial success (2026-12-02) — CLI commands exit `0` on success, `1` on user/validation/FAIL errors, and `2` on `trail ledger proof` `INCONCLUSIVE` (e.g., Testnet wipe or unreachable history) or disallowed cloud model guard
- [x] `[cli]` No raw stack traces without `--debug` (2026-12-02) — CLI failures use `raise typer.Exit(...) from None` with escaped Rich markup; Textual TUI worker failures route through `_worker_failed` without crashing the event loop
- [ ] `[mcp]` SKIP: not an MCP server
- [ ] `[mcp]` SKIP: not an MCP server
- [x] `[desktop]` Errors shown as user-friendly messages — no raw exceptions in UI (2026-12-02) — Textual TUI surfaces structured notifications and status indicators (`gm_degraded`, `last_settle_failed`, voice health) with dynamic Rich/Textual markup escaped; corrupt `run.json` and `secrets.json` files are quarantined (`*.corrupt-<ts>`) before refusal/rewrite rather than crashing
- [ ] `[vscode]` SKIP: not a VS Code extension

## C. Operator Docs

- [x] `[all]` README is current: what it does, install, usage, supported platforms + runtime versions (2026-12-02) — What's New covers `1.3.5`–`1.1.0`; `pip install escape-the-valley` and `npx @mcptoolshop/escape-the-valley` (`v1.3.5`) documented; Python 3.11+ stated
- [x] `[all]` CHANGELOG.md (Keep a Changelog format) (2026-12-02) — `## [Unreleased]` plus dated `Added`/`Changed`/`Fixed` sections through `## [1.3.5] - 2026-12-02`
- [x] `[all]` LICENSE file present and repo states support status (2026-12-02) — MIT `LICENSE` + bundled `THIRD_PARTY_NOTICES` (`trail licenses`); `SECURITY.md` and `docs/LEGACY-PYTHON.md` state Python `1.3.x` bug-fix maintenance status
- [x] `[cli]` `--help` output accurate for all commands and flags (2026-12-02) — `trail --help` and `site/src/content/docs/handbook/commands.md` document every shipped command and flag (`tui`, `new`, `play`, `status`, `journal`, `stats`, `postcard`, `self-check`, `version`, `licenses`, `ledger`, `parcel`, `wallet`, `--version`, `--licenses`, `--selfcheck`)
- [x] `[cli|mcp|desktop]` Logging levels defined: silent / normal / verbose / debug — secrets redacted at all levels (2026-12-02) — `--callouts verbose|minimal` and `NO_COLOR` supported; wallet/issuer seeds are never logged or printed
- [ ] `[mcp]` SKIP: not an MCP server
- [ ] `[complex]` SKIP: single-player terminal game — no daemon or on-call surface; `trail self-check` and the Troubleshooting handbook cover all local recovery flows

## D. Shipping Hygiene

- [x] `[all]` `verify` script exists (test + build + smoke in one command) (2026-12-02) — `scripts/verify.sh` runs `ruff check src/ tests/ scripts/ agents/` + offline `pytest` under `set -euo pipefail`, paired with `scripts/smoke_test_binary.py` + `scripts/check_glibc_floor.py` in `release-binaries.yml`
- [x] `[all]` Version in manifest matches git tag (2026-12-02) — 4-way lockstep across `pyproject.toml`, `src/escape_the_valley/__init__.py`, `package.json`, and `bin/escape-the-valley.js`, enforced by `tests/test_npx_launcher.py` and `.github/workflows/release.yml`
- [x] `[all]` Dependency scanning runs in CI (ecosystem-appropriate) (2026-12-02) — `ci.yml` runs pinned `pip-audit==2.9.0` on pushes/PRs, and `site/` lockfile passes `npm audit` with 0 vulnerabilities
- [ ] `[all]` SKIP: no `dependabot.yml` — org GitHub Actions policy forbids scheduled/Dependabot workflows on tool repos; dependency updates are audited via CI `pip-audit` and `npm audit`
- [x] `[npm]` `npm pack --dry-run` clean: no tests, docs, secrets, or build artifacts in tarball (2026-12-02) — `@mcptoolshop/escape-the-valley` `package.json` `files` whitelist ships only `bin/`, `README*.md`, `LICENSE`, and `CHANGELOG.md`, verified in `release.yml` before OIDC publish
- [x] `[pypi]` `python_requires` set (2026-12-02) — `requires-python = ">=3.11"`; CI matrix tests Python 3.11, 3.12, and 3.13 across Ubuntu, macOS, and Windows
- [x] `[pypi]` Clean wheel + sdist build (2026-12-02) — `python -m build` produces clean `escape_the_valley-1.3.5-py3-none-any.whl` and `.tar.gz` in an unprivileged build job prior to PyPI OIDC publish
- [ ] `[vsix]` SKIP: not a VS Code extension
- [ ] `[desktop]` SKIP: standalone PyInstaller archives are additive CLI binaries built in `release-binaries.yml` (`ubuntu:22.04` `GLIBC <= 2.35` + macOS + Windows) rather than an installer/desktop GUI app

## E. Identity (soft gate — does not block ship)

- [x] `[all]` Logo in README header (2026-12-02) — `README.md` loads canonical org logo `https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png` (`assets/readme-logo.png` and `site/public/ev-logo.png` match)
- [x] `[all]` Translations (polyglot-mcp, 8 languages) (2026-12-02) — `README.{ja,zh,es,fr,hi,it,pt-BR}.md` + English `README.md` present with `.polyglot-terms.json` term protection
- [x] `[org]` Landing page (@mcptoolshop/site-theme) (2026-12-02) — `site/` builds bespoke static landing page (`site/public/index.html`), Starlight handbook (`/escape-the-valley/handbook/`), and `404.html` cleanly into `site/dist/`
- [x] `[all]` GitHub repo metadata: description, homepage, topics (2026-12-02) — description, homepage `https://mcp-tool-shop-org.github.io/escape-the-valley/`, and topics configured on `mcp-tool-shop-org/escape-the-valley`

---

## Gate Rules

**Hard gate (A–D):** Must pass before any version is tagged or published.
If a section doesn't apply, mark `SKIP:` with justification — don't leave it unchecked.

**Soft gate (E):** Should be done. Product ships without it, but isn't "whole."

**Checking off:**
```
- [x] `[all]` SECURITY.md exists (2026-02-27)
```

**Skipping:**
```
- [ ] `[pypi]` SKIP: not a Python project
```
