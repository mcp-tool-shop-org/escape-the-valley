# Contributing to Escape the Valley

Thank you for helping keep **Escape the Valley** reliable and secure.

## Scope (`1.3.x` Maintenance Line)

The Python `1.3.x` release line is in bug-fix and security maintenance mode (see [docs/LEGACY-PYTHON.md](docs/LEGACY-PYTHON.md)). Pull requests that fix bugs, harden security, improve documentation, or strengthen test/fuzz coverage are welcome.

- **Security vulnerabilities:** Do **not** open a public issue or pull request. Report privately via [GitHub Security Advisories](https://github.com/mcp-tool-shop-org/escape-the-valley/security/advisories/new) or see [SECURITY.md](SECURITY.md).

## Local Development Setup

Requires **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/):

```bash
uv sync --frozen --extra dev --extra xrpl
```

## Verification Gates (Required Before Opening a PR)

Every change must pass lint, strict-warning tests, deterministic fuzz corpus checks, and Atlas boundary verification:

```bash
# 1. Ruff linter (zero warnings/errors across all source, scripts, tests, and fuzz targets)
uv run ruff check src/ tests/ scripts/ agents/ fuzz/

# 2. Test suite + deterministic fuzz corpus with warnings treated as errors
uv run pytest --tb=short -q -W error

# 3. Vendored third-party license accounting check
uv run python scripts/gen_third_party_notices.py --verify-pbs-archive --target all

# 4. Atlas architecture map check (if files or directories were added/moved; requires Node 22+)
npx --yes @dogfood-lab/atlas@1.28.0 map
npx --yes @dogfood-lab/atlas@1.28.0 check
```

### Running Native Atheris Fuzzing (Linux)

On Linux with `atheris` installed:

```bash
python fuzz/fuzz_trail_parsers_and_engine.py -atheris_runs=50000
```

## Coding & Review Standards

- **Determinism:** Never consume unseeded randomness inside engine mechanics; preserve `SeededRNG` replay determinism when GM narration is disabled (`--gm-off`).
- **Offline safety:** Unit and corpus tests must never perform live network requests to Ollama or XRPL Testnet.
- **License:** By submitting a contribution, you agree that your contribution is licensed under the repository's [MIT License](LICENSE).
