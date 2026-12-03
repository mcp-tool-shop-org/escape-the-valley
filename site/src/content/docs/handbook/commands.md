---
title: Commands
description: Full CLI reference for Escape the Valley.
sidebar:
  order: 7
---

## Global flags

| Flag | Description |
|------|-------------|
| `trail --version` / `-V` | Print machine-parseable version string (`trail <version>`) and exit |
| `trail --licenses` | Print MIT license and bundled third-party dependency notices (LF-normalized) and exit |
| `trail --selfcheck` | Verify offline TUI stylesheet, XRPL extra, and event library (`>=200` events) and exit |

## Game commands

| Command | Description |
|---------|-------------|
| `trail tui` | Launch the full-screen Textual UI (Ollama text narration is on by default when Ollama is running). `L` opens the ledger menu; with the backpack on, `R` proofs this save (does not Rest). `c` cycles pace. |
| `trail tui --seed <n>` | Start with a specific seed (`-s`; same seed and choices play the same run within one version) |
| `trail tui --continue` | Resume a saved game from `.trail/run.json` in the current working directory |
| `trail tui --gm-profile <name>` | Set GM profile (`-p`): `chronicler`, `fireside` (default), `lantern` |
| `trail tui --weirdness <0-3>` | Weirdness level (`-w`, default: `2`; `0`–`1` keeps folklore grounded) |
| `trail tui --gm-off` | Disable local Ollama AI narration (pure deterministic text) |
| `trail tui --model <name>` | Ollama model name (`-m`, default: `llama3.2`) |
| `trail tui --voice` | Enable spoken TTS audio (opt-in; requires `pip install "escape-the-valley[voice]"`; does not toggle the Ollama GM) |
| `trail tui --voice-pace <pace>` | Spoken voice pacing: `fast`, `normal` (default), `slow` |
| `trail tui --callouts <mode>` | Warning detail: `verbose` (default) or `minimal` |
| `trail new` | Start a new run in classic line-by-line CLI mode (supports `--seed`/`-s`, `--gm-profile`/`-p`, `--weirdness`/`-w`, `--gm-off`, `--model`/`-m`, `--callouts`) |
| `trail play` | Continue a saved run in classic CLI mode (supports `--gm-off`, `--model`/`-m`) |

## Status & diagnostics commands

| Command | Description |
|---------|-------------|
| `trail status` | Show current party, wagon, extended gear, and supplies |
| `trail journal` | Show recent journal entries |
| `trail journal -n <count>` | Show last `N` journal entries (`--limit`, default: `10`) |
| `trail stats` | Show run statistics and recorded story-memory card counts (notable events & crises remembered by the GM) |
| `trail stats --json` | Output run statistics as JSON |
| `trail stats --gm [--model <name>]` | Include local Ollama reachability and session GM reliability counters |
| `trail postcard` | Print the end-of-run postcard (Trail Ledger or XRPL settlement receipts) |
| `trail postcard --save` | Print and also write the postcard to `.trail/postcard-<run_id>.txt` |
| `trail self-check [--model <name>]` | Check save health, Ollama reachability/model (`-m`), event library, `[xrpl]`/`[voice]` extras, and `tui.tcss` |
| `trail version` | Show human-readable title and version |
| `trail licenses` | Show the game's MIT license and third-party notices (same output as `trail --licenses`) |

## Ledger commands

| Command | Description |
|---------|-------------|
| `trail ledger enable` | Enable XRPL Testnet backpack for the current save |
| `trail ledger disable` | Disable XRPL backpack (wallet kept for re-enable) |
| `trail ledger status` | Show backpack status, short address, and settlement counts |
| `trail ledger settle` | Manually settle a checkpoint |
| `trail ledger reconcile` | Retry pending settlements from transient network failures |
| `trail ledger proof` | Proof the loaded save against XRPL Testnet (`PASS` exit `0`, `FAIL` exit `1`, `INCONCLUSIVE` exit `2`) |
| `trail ledger wallet` | Show full wallet address, issuer, trust lines, and balances |

## Parcel commands

| Command | Description |
|---------|-------------|
| `trail parcel send <addr> <supply> <amount>` | Send core supplies (`food`, `water`, `meds`, `ammo`, `parts`) to another traveler via XRPL |
| `trail parcel list` | List received parcels (with pending parcel IDs) |
| `trail parcel accept <id>` | Accept a pending parcel (full ID or unique prefix) |
| `trail parcel sent` | List parcels you have sent |

## Wallet commands

| Command | Description |
|---------|-------------|
| `trail wallet share` | Print your XRPL Testnet wallet address for trading |
