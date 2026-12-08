<p align="center">
  <a href="README.md">English</a> | <a href="README.ja.md">日本語</a> | <a href="README.zh.md">中文</a> | <a href="README.es.md">Español</a> | <a href="README.fr.md">Français</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt-BR.md">Português (BR)</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png" width="400" alt="Ledger Trail: Escape the Valley">
</p>

<p align="center">
  <a href="https://github.com/mcp-tool-shop-org/escape-the-valley/actions"><img src="https://github.com/mcp-tool-shop-org/escape-the-valley/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/escape-the-valley/"><img src="https://img.shields.io/pypi/v/escape-the-valley" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
  <a href="https://mcp-tool-shop-org.github.io/escape-the-valley/"><img src="https://img.shields.io/badge/Landing_Page-live-blue" alt="Landing Page"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/mcp-tool-shop-org/escape-the-valley"><img src="https://api.scorecard.dev/projects/github.com/mcp-tool-shop-org/escape-the-valley/badge" alt="OpenSSF Scorecard"></a>
  <a href="https://www.bestpractices.dev/projects/17737"><img src="https://www.bestpractices.dev/projects/17737/badge" alt="OpenSSF Best Practices"></a>
</p>

<p align="center">
  <em>A survival game where the trail is the teacher and the ledger keeps you honest.</em>
</p>

---

## What Is This?

Escape the Valley is an Oregon Trail-style survival game that runs in your terminal. Lead a party of settlers through a procedurally generated wilderness. Manage food, water, wagon condition, and morale while navigating events, hazards, and hard choices.

An optional AI Game Master (powered by Ollama) narrates your journey with three distinct storytelling voices. An optional XRPL Testnet ledger backpack tracks your supply changes as on-chain receipts — proof that you survived, or proof that you tried.

## What's New

**1.3.5** — Saving in the middle of a trail event or an interrupted XRPL backpack setup now resumes cleanly where you left off. The full-screen TUI fixes overlay rendering, narrow-terminal focus borders, route-fork maps, and bottom bar layout, while `trail status` improves narrow-width wrapping and light-terminal readability. Handbook pages now share a unified light and dark theme, and `npx @mcptoolshop/escape-the-valley` launches the v1.3.5 binary.

**1.3.4** — XRPL Testnet wipes no longer turn an honest older save into a `FAIL`: `trail ledger proof` reports `INCONCLUSIVE` and names the missing account when the Testnet has been reset (while saves whose own math or memos disagree still report `FAIL`), and `trail ledger reconcile` / `trail ledger wallet` explain the reset instead of retrying blindly. Classic CLI camp prompts now accept action names and unambiguous prefixes alongside numbers (#22), `trail status` displays extended gear (#23, #106), importing `escape_the_valley.cli` no longer reconfigures `stdio` at import time (#27, #105), and Linux release binaries build in `ubuntu:22.04` with a verified `GLIBC <= 2.35` floor.

**1.3.3** — Reloading a save at a fork now puts you back in camp, where you left off, so a reloaded run plays the same as one you never closed (#41). Every death is now reported with its cause, including deaths while resting, hunting, repairing, hard-rationing, or from an event wound; they reach the Trail Ledger, stats, and the Game Master's memory (#42).

**1.3.2** — Per-`event_id` cooldown (`N=4`) prevents the same event skeleton from repeating on consecutive or near-consecutive turns (#21; 1.3.1 → 1.3.2 moves event draws after a repeat would have happened, so a run saved in 1.3.1 continues differently after upgrading to 1.3.2 because event draws move. Within one version, the same seed and the same choices play the same run). GM-off CLI Outcome panel renders the fallback summary once (#20), choice hints strip trailing double punctuation, and `1 mile remaining.` uses singular grammar. Corrupt `.trail/secrets.json` files are quarantined before rewrite (#31.7). `THIRD_PARTY_NOTICES*.txt` and `trail licenses` output are normalised to LF across all platforms, and CI verifies vendored licence integrity against the downloaded python-build-standalone archive (#31.1, #31.2, #31.3, #31.5).

**1.3.1** — CLI runs (`trail new` / `trail continue`) now emit memory cards and canonical cause-of-death like the TUI (`trail stats`, Trail Ledger death days, and GM memory briefs work in both modes). TUI Abandon Cargo reports the actual cargo dropped. Fork route prompts no longer burn a turn of wagon maintenance or escape-valve cooldown. Replay runs on the same seed get distinct `run_id`s for XRPL memos. GitHub Release / `npx` binaries now bundle `xrpl-py`. Windows piped output (`cp1252`) no longer crashes on Rich box-drawing characters (#19).

**1.3.0** — Four endings you can actually hit, including weathered. Wagon is a threat, not the whole game. Early Winter slows a tagged year. Desert fords stay off the sand. Hunt names who got hurt. `npx @mcptoolshop/escape-the-valley` launches the v1.3.0 binary (it had been stuck on the dead v1.1.1 GitHub artifact).

**1.2.1** — PyPI wheel actually uploads (Metadata-Version 2.3). Same product as 1.2.0.

**1.2.0** — GitHub Release binaries launch (event library + stylesheet bundled; smoke asserts `--help` and ≥200 events). `trail ledger proof` audits the loaded save. TUI shows seed/doctrine/twists/morale; `c` cycles pace; ledger menu `R` proofs this save. HUD readable at 80×24 and 120×30.

**1.1.1** — `pip install "escape-the-valley[voice]"` actually installs (the extra had pinned an unpublished package). The PyInstaller binary no longer pulls in the voice extra.

**1.1.0** — streaming narration, graded endings, events that can wound, on-ledger reconciliation proof, run artifacts.

Binaries attached to the v1.1.0 and v1.1.1 GitHub Releases do not launch (a relative import in the frozen entrypoint). Use `pip install escape-the-valley` or the v1.2.0+ GitHub binary / `npx` launcher.

## Quick Start

```bash
pip install escape-the-valley

# Zero-prerequisite npm launcher (GitHub v1.3.5 binary; v1.1.0 and v1.1.1
# artifacts do not start):
#   npx @mcptoolshop/escape-the-valley tui --seed 42

# Launch the full-screen TUI (recommended)
trail tui --seed 42

# Resume a saved game
trail tui --continue

# Spoken voice (opt-in; needs pip install "escape-the-valley[voice]").
# AI narration is already on by default when Ollama is running;
# pass --gm-off to disable the GM. --voice does not turn the GM on.
trail tui --seed 42 --voice

# With voice pacing control
trail tui --seed 42 --voice --voice-pace slow

# Without AI narration (deterministic mode; same seed and choices give the same run in this version)
trail tui --seed 42 --gm-off

# Use a specific Ollama model
trail tui --seed 42 --model mistral
```

## How to Play

Each turn you choose an action from camp:

| Action | What It Does |
|--------|-------------|
| **Travel** | Move toward the valley exit. Costs food and water. Risk of breakdown and events. |
| **Rest** | Heal the party, recover morale. Costs supplies but no progress. |
| **Hunt** | Spend ammo for a chance at food. Better in forests and plains. |
| **Repair** | Spend a spare part to fix the wagon. Critical for survival. |

**Events** interrupt travel with choices (A/B/C). Cautious choices are safer but cost time. Bold choices are faster but risky. There's no always-right answer.

**The wagon is everything.** If it breaks with no parts, the run is over. Keep it above half condition and do maintenance windows (rest then repair) for temporary breakdown resistance.

**Pace** controls speed vs. safety. Steady is the default. Hard pace covers more ground but burns more supplies and breaks wagons faster.

**Escape valves** (hard ration, desperate repair, abandon cargo) exist for emergencies. They have side effects and cooldowns — last resorts, not strategies.

For deeper tips, see the [Survival Guide](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/).

## GM Profiles

The AI narrator shapes the tone, not the mechanics. All three profiles play the same game.

- **Chronicler** — Grounded, practical, spare. Minimal folklore. Reports what happened.
- **Fireside** — Serious campfire narrator. Subtle uncanny moments. The default.
- **Lantern-Bearer** — Uncanny and liminal, but still grounded in consequences. The weird one.

Set with `--gm-profile`: `trail tui --gm-profile lantern`

## Supplies

The game tracks 12 resource types across two categories:

**Consumables:** food, water, firewood, meds, salt, ammo, lantern oil, cloth

**Gear:** parts, rope, tools, boots

The 5 core supplies (food, water, meds, ammo, parts) are the most critical. Extended supplies like firewood, salt, lantern oil, and cloth add depth: firewood fuels night camps, salt prevents food spoilage, lantern oil enables safer night travel, and cloth patches gear and wagon cover.

## Ledger Backpack (Optional)

The Ledger Backpack tracks your 5 core supplies (food, water, meds, ammo, parts) as tokens on the XRPL Testnet. Every town checkpoint records a settlement receipt on-chain. At the end of your run, your trail ledger includes transaction IDs anyone can look up on the Testnet, until it is next wiped: the Testnet is reset from time to time, which deletes every account on it. After a reset, `trail ledger proof` on an older save reports INCONCLUSIVE and names the missing account; the reset alone never makes it report FAIL ([handbook](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)).

Completely optional. The game plays identically with it off (the default). Enable it from the L menu in the TUI or via CLI:

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

In the TUI, **L** opens the ledger menu; with the backpack on, **R** proofs this save (same verdicts). It does not Rest.

Bundled in the `npx` / GitHub Release binary; for `pip` installs, run `pip install "escape-the-valley[xrpl]"` (or `pip install -e ".[xrpl]"`) for the `xrpl-py` dependency.

## Commands

| Command | Description |
|---------|-------------|
| `trail tui` | Launch the full-screen Textual UI |
| `trail new` | Start a new run (classic CLI mode) |
| `trail play` | Continue a saved run (classic CLI mode) |
| `trail status` | Show party, wagon, and supplies |
| `trail journal` | Show recent journal entries |
| `trail self-check` | Check game environment health |
| `trail version` | Show version |
| `trail licenses` | Show license and third-party notices (or `trail --licenses`) |
| `trail ledger status` | Show backpack status |
| `trail ledger enable` | Enable XRPL backpack |
| `trail ledger disable` | Disable XRPL backpack |
| `trail ledger settle` | Manually settle a checkpoint |
| `trail ledger reconcile` | Retry failed settlements |
| `trail ledger proof` | Proof the loaded save (PASS/FAIL/INCONCLUSIVE) |
| `trail ledger wallet` | Show wallet details |
| `trail stats` | Show run statistics and memory cards (supports `--json`, `--gm`) |
| `trail postcard` | Print end-of-run postcard (supports `--save`) |
| `trail parcel send <addr> <supply> <amount>` | Send supplies to another traveler |
| `trail parcel list` | List received parcels |
| `trail parcel accept <id>` | Accept a pending parcel |
| `trail parcel sent` | List parcels you have sent |
| `trail wallet share` | Print your wallet address for trading |

## Warning Callouts

By default, the game shows verbose warnings to help new players spot danger early. Experienced players can switch to minimal mode, which only shows cliff-edge warnings (last-moment, critical threats):

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## Troubleshooting

**If anything looks wrong, run `trail self-check` first.** It reports whether Ollama is reachable, whether your save loads, and which model is installed. Common issues and how to recover:

| Symptom | Cause | Fix |
|---------|-------|-----|
| **Generic / no narration** | Ollama isn't running (the GM is optional and falls back, never bricks) | Start Ollama (`ollama serve`), or play deterministically with `--gm-off`. Run `trail self-check` to confirm. |
| **Ledger pending / settlement failed** | XRPL Testnet is a public test network and is sometimes flaky | `trail ledger reconcile` retries the failed settlements; run it again when the network recovers. Supplies are correct locally either way. |
| **"Not on the XRPL Testnet"** | The Testnet was reset, which deletes every account on it | Nothing is wrong with your save, and supplies are correct locally. The proof reads INCONCLUSIVE, and reconcile can't settle on the old accounts. |
| **Save won't resume** | Launched from a different working directory, or `.trail/run.json` was truncated mid-write | Confirm you are in the folder where you started the run (saves live in `.trail/run.json`). If corrupt, the engine quarantines `.trail/run.json.corrupt-<timestamp>` before refusing it; recover from that backup or start a fresh run from a seed. |

The first narrated turn loads the model and can take 10-30s — that's normal, not a hang. Full details: [Troubleshooting handbook](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/).

## Requirements

- **PyPI (`pip install escape-the-valley`):** Python 3.11+ (plus optional `[xrpl]` or `[voice]` extras)
- **Standalone / npm launcher (`npx @mcptoolshop/escape-the-valley`):** Node.js 18+ (downloads the prebuilt GitHub Release binary with `xrpl-py` bundled; no Python install needed, while `--voice` requires a `pip` install)
- **Ollama** (optional, local AI narration)

## Security

No telemetry. No accounts. GM narration is on by default (HTTP to local Ollama); pass `--gm-off` to disable. XRPL is off until `trail ledger enable` (Testnet only). Voice is opt-in (`--voice`). See [SECURITY.md](SECURITY.md) for the full threat model.

## License

MIT — run `trail licenses` (or `trail --licenses`) to view the game's license and third-party dependency notices (also attached to each GitHub Release, one file per platform: `THIRD_PARTY_NOTICES-<os>-<arch>.txt`).

Built by <a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a>
