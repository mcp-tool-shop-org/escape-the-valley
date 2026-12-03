# Scorecard

> Score a repo before remediation. Fill this out first, then use SHIP_GATE.md to fix.

**Repo:** `mcp-tool-shop-org/escape-the-valley`
**Release:** `v1.3.5`
**Date:** `2026-12-02`
**Type tags:** `[pypi] [npm] [cli]`

## Pre-Remediation Assessment

| Category | Score | Notes |
|----------|-------|-------|
| A. Security | 8/10 | Testnet-only guard and `.trail/secrets.json` sidecar in place; CI/release workflows lacked explicit top-level `permissions: contents: read`, `persist-credentials: false`, and build/publish privilege separation in `publish.yml`. |
| B. Error Handling | 8/10 | Structured CLI hints and corrupt-save quarantine present; edge cases remained in multi-checkpoint offline `settle` deltas, TUI overlay hotkey isolation, Rich markup escaping on dynamic journal/status strings, and atomic `secrets.json` writes. |
| C. Operator Docs | 8/10 | Comprehensive README and Starlight handbook; `README.md` What's New and `SHIP_GATE.md` trailed `v1.3.4`, `beginners.md` contradicted `commands.md` on the TUI `c` pace key, and `--voice` was conflated with default Ollama text narration. |
| D. Shipping Hygiene | 8/10 | PyPI wheel/sdist, `ubuntu:22.04` `GLIBC <= 2.35` PyInstaller binaries, and `@mcptoolshop/escape-the-valley` OIDC wrapper working; `release.yml` did not verify `bin/escape-the-valley.js` launch-config tag/version lockstep and `SCORECARD.md` was unfilled. |
| E. Identity (soft) | 9/10 | Brand logo, 8-language READMEs, and bespoke landing page live; `site/astro.config.mjs` suppressed `404.html`, and `site/public/index.html` had relative `og:image`, body `<style>` tags, and sub-AA `#6f6553` muted text contrast. |
| **Overall** | **41/50** | Strong deterministic survival + XRPL proof core needing workflow least-privilege, engine/TUI edge-case fixes, and doc/landing polish. |

## Key Gaps

1. **Workflow least-privilege & 4-manifest release gate:** Scope `permissions` + `persist-credentials: false` across all 5 workflows, split `publish.yml` build vs OIDC publish jobs, and enforce `bin/escape-the-valley.js` tag/version parity in `release.yml`.
2. **Engine, save, and backpack edge cases:** Preserve the 200-seed step-for-step RNG oracle while fixing dead-member Healer targeting, final-node arrival halts, multi-checkpoint offline settlement deltas, atomic `secrets.json` permissions, and TUI overlay key isolation.
3. **Documentation & handbook accuracy:** Reconcile `beginners.md` (`c` cycles pace), complete `commands.md` (`postcard`, `stats --gm`, `--selfcheck`, `--weirdness`), separate default Ollama text narration from opt-in `[voice]` TTS, and bring `README.md`, `CHANGELOG.md`, and `SHIP_GATE.md` current with `v1.3.4`.
4. **Landing page & Starlight build:** Restore `dist/404.html`, move `<style>` blocks into `<head>`, add `<main>` landmark, raise muted text contrast above 4.5:1 WCAG AA, fix narrow-viewport flex/grid overflow, and use an absolute HTTPS `og:image` URL.

## Remediation Priority

| Priority | Item | Estimated effort |
|----------|------|-----------------|
| 1 | Engine/save/backpack/TUI bug fixes + regression tests (preserving 200-seed RNG oracle) | Medium |
| 2 | GitHub Actions least-privilege hardening + `bin/escape-the-valley.js` version gate + local-only `sim_gm_panel.py` guard | Small |
| 3 | Handbook, `README.md`, `CHANGELOG.md`, `SHIP_GATE.md`, `SCORECARD.md`, and landing page HTML/a11y polish | Small |

## Post-Remediation

| Category | Before | After |
|----------|--------|-------|
| A. Security | 8/10 | 10/10 |
| B. Error Handling | 8/10 | 10/10 |
| C. Operator Docs | 8/10 | 10/10 |
| D. Shipping Hygiene | 8/10 | 10/10 |
| E. Identity (soft) | 9/10 | 10/10 |
| **Overall** | 41/50 | **50/50** |
