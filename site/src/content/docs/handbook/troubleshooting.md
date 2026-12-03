---
title: Troubleshooting
description: Common issues on the trail, and the one command to run first.
sidebar:
  order: 8
---

Most problems fall into three buckets. **When anything looks wrong, run `trail self-check` first** — it tells you whether Ollama is reachable, whether your save loads, which model is installed, and whether optional `[xrpl]` / `[voice]` extras are present, so you don't have to guess.

```bash
trail self-check
```

## 1. The narration is generic, or there's no story at all

**Symptom:** turns are described in flat fallback text ("You travel. -3 food, -2 water.") with no atmosphere, or the GM never says anything beyond the bare numbers. In the TUI you may see a *GM degraded* note.

**Cause:** the AI Game Master needs [Ollama](https://ollama.com/) running locally. If Ollama isn't running, isn't installed, or doesn't have the configured model pulled, the game falls back to plain deterministic narration. **This is by design — a missing GM never bricks the game, it just removes the story layer.**

**Fix — pick one:**

- **Start Ollama** and try again: `ollama serve` (then in another terminal, confirm the model is pulled, e.g. `ollama pull llama3.2`).
- **Run `trail self-check`** to see exactly what's wrong — it reports whether Ollama is reachable at `OLLAMA_HOST` (default `http://localhost:11434`) and whether your `--model` is installed, with the exact `ollama pull` command if it isn't.
- **Play without the GM:** add `--gm-off`. The game plays identically; you just see the deterministic fallback text instead of narration. Good for speed runs or machines without Ollama.

The first narrated turn loads the model and can take 10–30 seconds — see [What to expect from AI narration](/escape-the-valley/handbook/beginners/#what-to-expect-from-ai-narration). A slow first turn is normal, not a hang.

## 2. The ledger says "pending" or a settlement failed

**Symptom:** a town checkpoint shows as pending, `trail ledger status` lists unsettled checkpoints, or the status line reports a failed settlement. With `trail ledger proof`, you may see an `INCONCLUSIVE` verdict.

**Cause:** usually the XRPL **Testnet** is temporarily slow or unreachable — requests time out, faucets stall, or settlements don't confirm. Your supplies stay accurate locally, and the unsettled receipt is queued in `.trail/run.json`, not lost. **The ledger is optional and never blocks play.**

**Fix (transient outage):**

```bash
trail ledger reconcile
```

This retries the queued settlements against the Testnet once the network recovers. `trail ledger status` shows what's still outstanding.

**When the XRPL Testnet has been reset:** the public XRPL Testnet is wiped periodically, which deletes every Testnet account. After a reset, `trail ledger reconcile` stops before sending anything and reports that the save's account is no longer on the Testnet (retrying will not recreate the old account), and `trail ledger proof` reports `INCONCLUSIVE` rather than `FAIL` so long as your save's own math agrees with itself. Your local run and supplies remain completely playable — see [When the Testnet is reset](/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset).

## 3. A saved game won't resume

**Symptom:** `trail tui --continue` reports no saved game, or `trail self-check` says the save "exists but could not be loaded."

**Cause:** either `trail` was launched from a different working directory than where you started the run (saves are stored per-directory in `.trail/run.json`), or `.trail/run.json` was truncated/corrupted (or came from an incompatible future `save_version`). To keep one bad write from costing you the file forever, the engine **quarantines a corrupt file before refusing it**, renaming `.trail/run.json` to `.trail/run.json.corrupt-<timestamp>` (and `.trail/secrets.json` to `.trail/secrets.json.corrupt-<timestamp>` if the local ledger key sidecar was damaged) so your next save can't overwrite the evidence.

**Fix:**

- **Check your working directory first** — `cd` back to the folder where you originally started the run before calling `trail tui --continue` or `trail play`.
- **Check `trail self-check`** — it reports whether `.trail/run.json` (and `.trail/secrets.json` when the backpack is enabled) loaded cleanly in the current directory.
- **Inspect `.trail/`:** look in the `.trail/` directory inside the folder where you run `trail` for `run.json.corrupt-<timestamp>`. If you have tooling to repair a truncated JSON file, the most recent backup is your recovery candidate; otherwise it preserves a record of what was lost.
- **Start fresh** if no backup is recoverable: `trail tui --seed <number>` begins a new run. Within one version, the same seed and the same choices play the same run, and reloading a save — including at a route fork or mid-event — picks up right where you left off (if you saved while choosing a route at a fork, the reloaded run opens at camp at that fork; choose `Travel` once more to re-open the route choices at zero game-time cost).

## Still stuck?

`trail self-check` is the single best first step for all three cases above — it surfaces the GM, save, secrets sidecar, optional extras, and model state in one place. Beyond that, the game is fully playable offline with `--gm-off` and with the ledger disabled (the default), so you can always fall back to the deterministic core game.
