# Legacy Python Status (1.3.x)

The Python 1.3.x implementation of Escape the Valley is legacy from this release onward.

- **Bug-fix-only maintenance:** The Python 1.3.x line is frozen to bug fixes only.
- **New development in Rust 2.0:** All new content, features, and gameplay mechanics go to the Rust 2.0 game.
- **Continued installability and verification:** The Python package remains installable and is kept to verify existing 1.3.x saves and XRPL trail ledgers (use `trail status`, `trail ledger proof`, `trail self-check`, or `trail tui --continue --gm-off` / `trail play --gm-off` when resuming or verifying offline without Ollama).

**Verification preconditions:** Save-verification commands read `.trail/run.json` (and `.trail/secrets.json` for ledger-enabled runs) from the current working directory. On `pip` installs, `trail ledger proof` requires `pip install "escape-the-valley[xrpl]"` (bundled in standalone release binaries) and live XRPL Testnet connectivity, returning `INCONCLUSIVE` (exit code `2`) when offline or after a Testnet reset.

**Saves at a fork:** the game saves after every step, and a save does not record which screen was open. If you quit while choosing a route at a fork, the reloaded game opens at camp at that fork; choose Travel once more to see the routes again. This costs no game time and changes nothing else.
