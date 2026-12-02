#!/usr/bin/env python3
"""Post-build smoke test for the PyInstaller-frozen release binary.

Added for F-a4d8291c / F-a6fa29e0 (dogfood-swarm wave 2, ci-tooling domain).
Extended for F-03194eb2 (wave 4) to close the stylesheet gap checks 1-2
leave open -- see that check's docstring note below before assuming this
script's coverage from its wave-2 history alone.

release-binaries.yml previously went straight from `pyinstaller` to
`upload-artifact` with nothing that actually *ran* the binary it just built.
That let a 100%-reproducible startup crash (a package-relative import in
__main__.py -- fixed alongside this script) ship undetected through the
v1.1.0 and v1.1.1 GitHub Releases: the build step succeeded, the artifact
uploaded, and every status check went green.

A `--help`-only smoke test would not have caught the other half of that same
finding: PyInstaller was never told to bundle
`escape_the_valley/data/event_skeletons.json` (~200 of the game's ~260
events) or `escape_the_valley/tui.tcss` (the Textual stylesheet the `tui`
subcommand needs to start). A stylesheet-only fix ships a binary that starts
cleanly and silently runs a quarter-game -- so this script asserts the
*loaded* event count via __main__.py's ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT
hook, not just the process exit code of an argument-parsing path that never
touches game content.

F-03194eb2: for one full wave, checks 1-2 above were (mis)described as
covering *both* bundled files from F-a4d8291c. They do not: `--help` exits
before constructing LedgerTrailApp (Click/Typer resolves it without running
any subcommand body), and the event-count hook calls build_event_library()
directly -- neither ever touches Textual's CSS_PATH. A missing or typo'd
tui.tcss --add-data passed both checks and would only break once a player
opened the `tui` subcommand. Check 3 below closes that gap via __main__.py's
ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK hook, which constructs LedgerTrailApp()
and forces its stylesheet to actually be read off disk (Textual does not do
this at __init__ time -- only at mount/run, which a CI runner has no
terminal to reach).

Usage:
    python scripts/smoke_test_binary.py <path-to-binary>

Exits 0 on success, 1 on any smoke-test failure, 2 on usage error.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

# 260 events exist today: 60 hardcoded in events.py + ~200 loaded from
# data/event_skeletons.json (build_event_library() combines both). This
# floor sits well above the 60-event hardcoded-only failure mode (missing or
# unbundled JSON) but below 260 so ordinary content growth/trimming of the
# JSON library doesn't require editing this script every time.
MIN_EXPECTED_EVENTS = 200

TIMEOUT_SECONDS = 60

_SMOKE_HOOK_VARS = (
    "ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT",
    "ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK",
)


def sanitized_env(base_env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return a copy of `base_env` (or `os.environ`) with smoke hook vars stripped."""
    env = dict(os.environ if base_env is None else base_env)
    for var in _SMOKE_HOOK_VARS:
        env.pop(var, None)
    return env


def _run(binary: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [binary, *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_SECONDS,
        env=env,
    )


def _to_text(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def _run_checked(
    label: str, binary: str, *args: str, env: dict | None = None
) -> subprocess.CompletedProcess | None:
    try:
        return _run(binary, *args, env=env)
    except subprocess.TimeoutExpired as exc:
        partial = subprocess.CompletedProcess(
            [binary, *args],
            returncode=-1,
            stdout=_to_text(exc.stdout),
            stderr=_to_text(exc.stderr),
        )
        _fail(f"{label} timed out after {exc.timeout}s", partial)
        return None
    except OSError as exc:
        _fail(f"{label} failed to launch: {exc}")
        return None


def _fail(message: str, result: subprocess.CompletedProcess | None = None) -> int:
    print(f"SMOKE TEST FAILED: {message}", file=sys.stderr)
    if result is not None:
        print(f"--- exit code: {result.returncode} ---", file=sys.stderr)
        print("--- stdout ---", file=sys.stderr)
        print(result.stdout, file=sys.stderr)
        print("--- stderr ---", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Post-build smoke test for the PyInstaller-frozen escape-the-valley binary.",
    )
    parser.add_argument("binary", help="Path to the built release binary")
    args = parser.parse_args(argv)

    binary = str(Path(args.binary).resolve())
    if not Path(binary).exists():
        print(f"SMOKE TEST FAILED: binary not found at {binary}", file=sys.stderr)
        return 1

    base_env = sanitized_env()

    # 1. Does the binary even start? This alone would have caught F-a4d8291c's
    #    relative-import crash (ImportError on every invocation, including
    #    --help).
    print(f"[smoke] running: {binary} --help")
    result = _run_checked("`--help`", binary, "--help", env=base_env)
    if result is None:
        return 1
    if result.returncode != 0:
        return _fail(f"`--help` exited {result.returncode}", result)
    print("[smoke] --help OK")

    # 2. Does the event library actually load its full content? This is the
    #    check a startup-only smoke test would miss (F-a4d8291c part 2): a
    #    binary missing event_skeletons.json starts fine and answers --help
    #    fine, then silently plays a quarter-game.
    print("[smoke] running event-count self-test "
          "(ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT=1)")
    env = dict(base_env)
    env["ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT"] = "1"
    result = _run_checked("event-count self-test", binary, env=env)
    if result is None:
        return 1
    if result.returncode != 0:
        return _fail(f"event-count self-test exited {result.returncode}", result)

    try:
        count = int(result.stdout.strip())
    except ValueError:
        return _fail(
            f"could not parse event count from stdout: {result.stdout!r}", result
        )

    print(f"[smoke] event library reports {count} events "
          f"(floor: {MIN_EXPECTED_EVENTS})")
    if count < MIN_EXPECTED_EVENTS:
        return _fail(
            f"only {count} events loaded (< {MIN_EXPECTED_EVENTS}). This is "
            "the quarter-game failure mode -- data/event_skeletons.json is "
            "likely missing from the bundle (check --add-data in "
            "release-binaries.yml's 'Build binary' step)."
        )

    # 3. Does the TUI's stylesheet actually load? (F-03194eb2) Neither check
    #    above touches it: `--help` exits before constructing LedgerTrailApp,
    #    and the event-count hook only calls build_event_library(). A binary
    #    missing tui.tcss -- or built with a typo'd/dropped --add-data DEST
    #    for it -- passes checks 1-2 above and only breaks once a player
    #    actually opens the `tui` subcommand.
    print("[smoke] running TUI stylesheet self-test "
          "(ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK=1)")
    env = dict(base_env)
    env["ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK"] = "1"
    result = _run_checked("TUI stylesheet self-test", binary, env=env)
    if result is None:
        return 1
    if result.returncode != 0:
        return _fail(f"TUI stylesheet self-test exited {result.returncode}", result)
    if "TUI_CHECK_OK" not in result.stdout:
        return _fail(
            "TUI stylesheet self-test exited 0 but did not print the "
            "expected OK marker -- treating as inconclusive, not a pass",
            result,
        )
    print("[smoke] tui.tcss loads OK")

    # 4. Can the frozen binary import xrpl (_HAS_XRPL is True)? (M-6)
    #    Uses `self-check` with an unroutable local OLLAMA_HOST so the probe
    #    runs completely offline in milliseconds.
    print("[smoke] running self-check for xrpl extra")
    env = dict(base_env)
    env["OLLAMA_HOST"] = "http://127.0.0.1:1"
    result = _run_checked("`self-check`", binary, "self-check", env=env)
    if result is None:
        return 1
    if result.returncode != 0:
        return _fail(f"`self-check` exited {result.returncode}", result)
    if "xrpl extra present" not in result.stdout:
        return _fail(
            "`self-check` did not report `xrpl extra present` (_HAS_XRPL is "
            "False in the frozen binary -- check `.[xrpl]` and "
            "`--collect-submodules xrpl` in release-binaries.yml)",
            result,
        )
    print("[smoke] xrpl extra present OK")

    # 5. Are third-party license notices bundled and readable via `licenses`?
    #    (issue #28) Asserts the game's own license, CPython's PSF license,
    #    and at least xrpl-py, rich, and textual are present in the output.
    print("[smoke] running: licenses")
    result = _run_checked("`licenses`", binary, "licenses", env=base_env)
    if result is None:
        return 1
    if result.returncode != 0:
        return _fail(f"`licenses` exited {result.returncode}", result)
    required_markers = (
        "MIT License",
        "Copyright (c) 2026 mcp-tool-shop",
        "PYTHON SOFTWARE FOUNDATION LICENSE",
        "xrpl-py",
        "rich",
        "textual",
    )
    missing_markers = [m for m in required_markers if m not in result.stdout]
    if missing_markers:
        return _fail(
            f"`licenses` output missing expected markers: {missing_markers} "
            "(check THIRD_PARTY_NOTICES.txt generation and --add-data in "
            "release-binaries.yml)",
            result,
        )
    print("[smoke] third-party licenses present OK")

    print("[smoke] PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
