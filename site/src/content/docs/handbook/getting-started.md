---
title: Getting Started
description: Install Escape the Valley and play your first game.
sidebar:
  order: 1
---

## Requirements

- Python 3.11+
- Ollama (optional, for local AI text narration — on by default when Ollama is running)
- `xrpl-py` (optional, for XRPL Testnet ledger backpack; bundled in GitHub Release / `npx` binaries)
- `voice-soundboard` via `[voice]` extra (optional, for spoken TTS audio with `--voice`)

## Install

```bash
pip install escape-the-valley
```

Zero-prerequisite npm launcher (downloads the v1.3.4 GitHub binary):

```bash
npx @mcptoolshop/escape-the-valley tui --seed 42
```

For optional extras or local development:

```bash
# Optional: XRPL Testnet ledger backpack (for pip installs)
pip install "escape-the-valley[xrpl]"

# Optional: spoken voice narration (--voice)
pip install "escape-the-valley[voice]"

# Development (editable + test/lint tooling)
pip install -e ".[dev,xrpl]"
```

## First, check your environment

Before your first run, confirm the game can see everything it needs:

```bash
trail self-check
```

This is the first thing to run if anything ever looks wrong. It reports whether Ollama is reachable, whether a save loads, which model is installed, and whether optional `[xrpl]` / `[voice]` extras are present — so you never have to guess. See [Troubleshooting](/escape-the-valley/handbook/troubleshooting/) for what each result means.

## Play your first game

The full-screen TUI is the recommended way to play (AI text narration is active automatically when local Ollama is running):

```bash
trail tui --seed 42
```

With `--seed`, within one version, the same seed and the same choices play the same run.

### Other launch options

```bash
# Add spoken TTS audio (opt-in; requires pip install "escape-the-valley[voice]")
trail tui --seed 42 --voice

# With a specific local Ollama model
trail tui --seed 42 --model mistral

# Without AI narration (pure deterministic mode)
trail tui --seed 42 --gm-off

# Resume a saved game (run from the same folder — saves live in .trail/run.json)
trail tui --continue

# Classic CLI mode (no full-screen TUI)
trail new --seed 42
trail play
```

## What you'll see

The TUI shows your party status, supplies, wagon condition, and morale. Each turn you pick an action from camp: travel, rest, hunt, or repair (`c` cycles travel pace). Events interrupt travel with choices (`A` / `B` / `C`). Towns offer safe harbor and trading.

Your goal: reach the valley exit before your supplies run out or your wagon breaks beyond repair.

## Next steps

Read the [Survival Guide](/escape-the-valley/handbook/survival-guide/) for tips that will keep your party alive longer.
