"""CLI entry point — Typer commands for Escape the Valley."""

from __future__ import annotations

import io
import os
import re
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from . import __version__
from .engine import GameEngine
from .gm import GMConfig, _normalize_ollama_host
from .models import GMProfile
from .save import LoadResult, has_save, load_game, load_game_result
from .ui import (
    _ensure_utf8_stdio,
    _no_color,
    show_journal,
    show_status,
    show_title_screen,
)
from .worldgen import create_new_run

_ORIG_LOAD_GAME = load_game
_ORIG_LOAD_GAME_RESULT = load_game_result


def _load_save_result() -> LoadResult:
    """Load saved game via load_game_result(), honoring legacy load_game monkeypatches."""
    if load_game is not _ORIG_LOAD_GAME:
        state = load_game()
        if state is None:
            return LoadResult(ok=False, reason="no_save")
        return LoadResult(ok=True, state=state)
    if load_game_result is not _ORIG_LOAD_GAME_RESULT:
        return load_game_result()
    from . import save as save_mod

    return save_mod.load_game_result()


def _require_save(
    *,
    no_save_msg: str = "No saved game found.",
    no_save_exit: int = 1,
    no_save_style: str = "red",
):
    """Load save or print an actionable diagnostic for no_save/corrupt/incompatible."""
    res = _load_save_result()
    if res.ok and res.state is not None:
        return res.state
    if res.reason == "corrupt":
        console.print(
            "[red]Saved game is corrupt and could not be loaded "
            "(backed up in .trail/). Use 'trail new' or 'trail tui' "
            "to start a new run.[/red]"
        )
        raise typer.Exit(1)
    if res.reason == "incompatible":
        console.print(
            "[red]Saved game was created by a newer version of Escape the Valley "
            "and cannot be loaded here. Upgrade before continuing, or back up "
            ".trail/run.json before starting a new run.[/red]"
        )
        raise typer.Exit(1)
    console.print(f"[{no_save_style}]{no_save_msg}[/{no_save_style}]")
    raise typer.Exit(no_save_exit)


def _version_string() -> str:
    """Single source of truth for the machine-parseable version line.

    Reused by --version, the `version` command, and `self-check` so automation
    sees one consistent string instead of three divergent ones (cli-tui-006).
    """
    return f"trail {__version__}"


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(_version_string())
        raise typer.Exit()


@contextmanager
def _handle_broken_pipe():
    """Exit cleanly (status 0) if stdout closes early (e.g. piped to `head`)."""
    try:
        yield
    except BrokenPipeError:
        try:
            fd = sys.stdout.fileno()
        except Exception:
            sys.stdout = io.StringIO()
        else:
            devnull = os.open(os.devnull, os.O_WRONLY)
            try:
                os.dup2(devnull, fd)
            finally:
                os.close(devnull)
        raise typer.Exit(0) from None


def _emit_licenses_text() -> None:
    """Emit THIRD_PARTY_NOTICES.txt with LF line endings on all platforms (N2)."""
    from .notices import get_third_party_notices_text

    text = get_third_party_notices_text().replace("\r\n", "\n").replace("\r", "\n")
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        try:
            reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except Exception:
            pass
    with _handle_broken_pipe():
        typer.echo(text, nl=False)


def _licenses_callback(value: bool) -> None:
    if value:
        _emit_licenses_text()
        raise typer.Exit()


def _run_selfcheck() -> str:
    """Import lazy TUI and XRPL extensions and verify bundled assets offline."""
    import textual
    import xrpl
    from textual.css.errors import StylesheetError
    from textual.css.tokenizer import TokenError
    from xrpl.clients import JsonRpcClient
    from xrpl.core import addresscodec, keypairs
    from xrpl.wallet import Wallet

    from .backpack import _HAS_XRPL
    from .events import build_event_library
    from .tui_app import LedgerTrailApp

    _ = (JsonRpcClient, addresscodec, keypairs, Wallet)
    if not _HAS_XRPL:
        raise RuntimeError("xrpl extra is not active (_HAS_XRPL is False)")

    probe = LedgerTrailApp()
    try:
        probe.stylesheet.read_all(probe.css_path)
        probe.stylesheet.parse()
    except (StylesheetError, TokenError) as exc:
        raise RuntimeError(f"tui.tcss failed to load: {exc}") from exc
    rule_count = len(probe.stylesheet.rules)
    if rule_count == 0:
        raise RuntimeError("tui.tcss parsed to zero rules")

    event_count = len(build_event_library())
    if event_count < _EVENT_LIBRARY_FLOOR:
        raise RuntimeError(
            f"event library loaded {event_count} events (< {_EVENT_LIBRARY_FLOOR})"
        )

    textual_ver = getattr(textual, "__version__", None) or "ok"
    xrpl_ver = getattr(xrpl, "__version__", None) or "ok"
    return (
        f"selfcheck ok: {_version_string()} "
        f"textual={textual_ver} xrpl={xrpl_ver} "
        f"events={event_count} css_rules={rule_count}"
    )


def _selfcheck_callback(value: bool) -> None:
    if value:
        try:
            summary = _run_selfcheck()
        except Exception as exc:
            typer.echo(f"SELFCHECK FAILED: {exc}", err=True)
            raise typer.Exit(1) from None
        typer.echo(summary)
        raise typer.Exit(0)


# Classic-address shape: leading 'r', base58 alphabet, 25-35 chars total.
# Used as a fallback when xrpl-py is not installed (cli-tui-002).
_CLASSIC_ADDR_RE = re.compile(
    r"^r[1-9A-HJ-NP-Za-km-z]{24,34}$"
)


def _postcard_lines(state) -> list[str]:
    """Build the end-of-run postcard lines (read-only, ledger domain).

    FEAT-CLITUI-01: a run that used the Ledger Backpack (has settlements) gets
    the XRPL-receipted postcard; otherwise the plain trail ledger. Both are pure
    string builders in ledger.py — nothing here mutates state or hits a network.
    """
    from .ledger import build_trail_ledger, build_xrpl_postcard

    if state.backpack.enabled and state.backpack.settlements:
        return build_xrpl_postcard(state)
    return build_trail_ledger(state)


def write_postcard_file(
    state,
    lines: list[str] | None = None,
    *,
    base_path: Path | None = None,
) -> Path:
    """Write the run's postcard to .trail/postcard-<run_id>.txt; return the path.

    FEAT-CLITUI-01: the share/export path for the end-of-run postcard. Used by
    both the `trail postcard --save` CLI command and the TUI's copy action, so
    the file name + location are defined once. Plain UTF-8 text, no Rich markup,
    so the file is shareable as-is. Creates the .trail directory if needed.
    """
    from .save import SAVE_DIR, _atomic_write_text

    if lines is None:
        lines = _postcard_lines(state)

    base = base_path or Path(".")
    out_dir = base / SAVE_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_id = str(getattr(state, "run_id", "") or "run")
    safe_id = re.sub(r"[^A-Za-z0-9_-]+", "_", raw_id).strip("_") or "run"
    path = out_dir / f"postcard-{safe_id}.txt"
    resolved_dir = out_dir.resolve()
    resolved_path = path.resolve()
    if resolved_path.parent != resolved_dir:
        raise ValueError(f"unsafe postcard path derived from run_id: {raw_id!r}")
    _atomic_write_text(path, "\n".join(lines) + "\n")
    return path


def _is_valid_recipient(address: str) -> bool:
    """Validate an XRPL classic address without a network call.

    Prefers xrpl-py's checksum-aware validator (guarded behind the same
    availability check the manager uses); falls back to a base58 shape regex
    so validation still happens when xrpl-py is absent (cli-tui-002).
    """
    if not address:
        return False

    from .backpack import _HAS_XRPL

    if _HAS_XRPL:
        from xrpl.core.addresscodec import is_valid_classic_address

        return is_valid_classic_address(address)

    return bool(_CLASSIC_ADDR_RE.match(address))


app = typer.Typer(
    name="trail",
    help="Escape the Valley: Ledger Trail — Oregon Trail-style survival game",
    no_args_is_help=True,
)
# Issue #27: _ensure_utf8_stdio() must NOT run at import time (importing
# this module as a library must never mutate sys.stdout/sys.stderr). It runs
# only from main_callback below, which Typer invokes once per actual CLI run.
console = Console(no_color=_no_color())


def _network_hint(action: str) -> None:
    """Structured next-step hint after a ledger/parcel round-trip fails.

    cli-tui-B-04: a bare red error leaves the player stuck. These XRPL calls
    can stall on a slow/unreachable testnet; on failure we name the likely
    cause and the exact command to recover, so a transient outage is
    actionable rather than a dead end.
    """
    console.print(
        "[dim]hint: the XRPL testnet may be slow or unreachable. "
        f"{action}[/dim]"
    )


def _emit_failure_hint(error_kind: str, network_action: str) -> None:
    """Emit an accurate hint matching why a ledger/parcel command failed."""
    if error_kind == "missing_secrets":
        console.print(
            "[dim]hint: wallet secrets live in .trail/secrets.json. "
            "Restore that file or run `trail ledger disable` to play offline.[/dim]"
        )
        return
    if error_kind in ("extra_missing", "validation", "not_enabled"):
        return
    _network_hint(network_action)


def _run_with_spinner(message: str, fn):
    """Run a blocking network round-trip under a Rich status spinner.

    cli-tui-B-04: every ledger/parcel call can block for tens of seconds on
    the testnet. The spinner gives the player visible feedback that the CLI
    is working, not hung. Any exception is re-raised to the caller after the
    spinner closes so the command can render its own structured error.
    """
    with console.status(message, spinner="dots"):
        return fn()


@app.callback(invoke_without_command=True)
def main_callback(
    _version: bool = typer.Option(
        False, "--version", "-V", callback=_version_callback, is_eager=True,
        help="Show version and exit.",
    ),
    _licenses: bool = typer.Option(
        False, "--licenses", callback=_licenses_callback, is_eager=True,
        help="Show third-party license notices and exit.",
    ),
    _selfcheck: bool = typer.Option(
        False, "--selfcheck", callback=_selfcheck_callback, is_eager=True,
        help="Import TUI and XRPL extensions offline and exit.",
    ),
) -> None:
    """Escape the Valley: Ledger Trail — Oregon Trail-style survival game."""
    _ensure_utf8_stdio()


@app.command()
def new(
    seed: int | None = typer.Option(
        None,
        "--seed",
        "-s",
        help="RNG seed; the same seed and choices give the same run in this version",
    ),
    profile: str = typer.Option(
        "fireside",
        "--gm-profile",
        "-p",
        help="GM personality: chronicler, fireside, lantern",
    ),
    weirdness: int = typer.Option(2, "--weirdness", "-w", help="Weirdness level 0-3"),
    gm_off: bool = typer.Option(False, "--gm-off", help="Disable Ollama GM (deterministic only)"),
    model: str = typer.Option("llama3.2", "--model", "-m", help="Ollama model name"),
    callouts: str = typer.Option(
        "verbose", "--callouts",
        help="Warning detail: verbose or minimal",
    ),
) -> None:
    """Start a new run."""
    show_title_screen()

    # Parse profile
    try:
        gm_profile = GMProfile(profile.lower())
    except ValueError:
        console.print(
            f"[red]Unknown profile: {escape(profile)}. "
            "Use chronicler, fireside, or lantern.[/red]"
        )
        raise typer.Exit(1) from None

    weirdness = max(0, min(3, weirdness))
    callouts = callouts.lower()
    if callouts not in ("verbose", "minimal"):
        console.print("[red]--callouts must be 'verbose' or 'minimal'[/red]")
        raise typer.Exit(1)

    # Check for existing save
    if has_save():
        if not typer.confirm("A saved game exists. Start a new one? (old save will be lost)"):
            raise typer.Exit(0)

    # Create new run
    state = create_new_run(seed=seed, gm_profile=gm_profile, weirdness_level=weirdness)
    state.callout_level = callouts

    console.print(f"  Run ID: [bold]{state.run_id}[/bold]")
    console.print(f"  Seed: [bold]{state.seed}[/bold]")
    console.print(f"  Profile: [bold]{gm_profile.value}[/bold]")
    console.print(f"  Weirdness: [bold]{weirdness}[/bold]")
    console.print(f"  Twists: [bold]{', '.join(t.value for t in state.twists)}[/bold]")
    console.print(f"  Doctrine: [bold]{state.doctrine}[/bold]")
    console.print(f"  Taboo: [bold]{state.taboo}[/bold]")
    console.print(f"  Party: [bold]{', '.join(m.name for m in state.party.members)}[/bold]")
    console.print()

    # Configure GM
    gm_config = GMConfig(
        host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
        model=model,
        enabled=not gm_off,
    )

    engine = GameEngine(state, gm_config)
    try:
        engine.run()
    finally:
        close_fn = getattr(engine, "close", None)
        if callable(close_fn):
            close_fn()


@app.command()
def play(
    gm_off: bool = typer.Option(False, "--gm-off", help="Disable Ollama GM"),
    model: str = typer.Option("llama3.2", "--model", "-m", help="Ollama model name"),
) -> None:
    """Continue a saved run."""
    show_title_screen()

    state = _require_save(no_save_msg="No saved game found. Use 'trail new' to start one.")

    if state.game_over:
        console.print("[yellow]This run is over. Use 'trail new' to start a fresh one.[/yellow]")
        raise typer.Exit(0)

    console.print(f"  Resuming run [bold]{escape(str(state.run_id))}[/bold] — Day {state.day}")
    console.print()

    gm_config = GMConfig(
        host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
        model=model,
        enabled=not gm_off,
    )

    engine = GameEngine(state, gm_config)
    try:
        engine.run()
    finally:
        close_fn = getattr(engine, "close", None)
        if callable(close_fn):
            close_fn()


@app.command()
def status() -> None:
    """Show current party, wagon, and supplies."""
    state = _require_save()

    with _handle_broken_pipe():
        show_status(state)


@app.command()
def journal(
    limit: int = typer.Option(
        10, "--limit", "-n", min=1, help="Number of entries to show",
    ),
) -> None:
    """Show recent journal entries."""
    state = _require_save()

    with _handle_broken_pipe():
        show_journal(state.journal, limit)


def _model_present(configured: str, available: list[str]) -> bool:
    """True if the configured game model is among Ollama's models.

    Ollama reports tagged names ('llama3.2:latest'); a bare configured name
    ('llama3.2') should match the untagged form too (cli-tui-B-05).
    """
    if configured in available:
        return True
    base = configured.split(":", 1)[0]
    return any(
        name == base or name.split(":", 1)[0] == base
        for name in available
    )


# Same floor as scripts/smoke_test_binary.MIN_EXPECTED_EVENTS. Missing JSON
# loads the ~60 hardcoded events (quarter-game). Self-check reports the count
# so we do not add a third __main__.py env hook (F-6af2cd01).
_EVENT_LIBRARY_FLOOR = 200


@app.command(name="self-check")
def self_check(
    model: str = typer.Option(
        "llama3.2", "--model", "-m",
        help="Game model to verify is installed in Ollama",
    ),
) -> None:
    """Check game environment health."""
    console.print("[bold]Escape the Valley — Self Check[/bold]\n")
    console.print(f"  {_version_string()}")

    # Check save directory
    if has_save():
        load_res = _load_save_result()
        if load_res.ok and load_res.state:
            st = load_res.state
            console.print(
                f"  [green]Save found:[/green] Run {escape(str(st.run_id))}, Day {st.day}"
            )
            bp = getattr(st, "backpack", None)
            if bp is not None and (
                bp.enabled or bp.wallet_address or bp.issuer_address
            ):
                missing_wallet = bool(bp.wallet_address and not bp.wallet_secret)
                missing_issuer = bool(bp.issuer_address and not bp.issuer_secret)
                if missing_wallet or missing_issuer or (
                    bp.enabled and (not bp.wallet_secret or not bp.issuer_secret)
                ):
                    console.print(
                        "  [yellow]Backpack secrets missing:[/yellow] "
                        ".trail/secrets.json lacks wallet/issuer seed(s) for this save."
                    )
        elif load_res.reason == "corrupt":
            console.print(
                "  [yellow]Save file is corrupt (backed up in .trail/).[/yellow]"
            )
        elif load_res.reason == "incompatible":
            console.print(
                "  [yellow]Save file is from a newer version (incompatible).[/yellow]"
            )
        else:
            console.print("  [yellow]Save file exists but could not be loaded.[/yellow]")
    else:
        console.print("  [dim]No saved game.[/dim]")

    # Check Ollama
    host = _normalize_ollama_host(os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    resp = None
    try:
        import httpx

        resp = httpx.get(f"{host}/api/tags", timeout=5)
    except Exception:
        # cli-tui-B-05: unreachable Ollama gets an actionable next step, not
        # just a red line. The GM is optional, so name the no-GM escape too.
        console.print(f"  [red]Ollama not reachable[/red] at {escape(host)}")
        console.print(
            "  [dim]hint: start Ollama (ollama serve) "
            "or play without the GM: trail tui --gm-off[/dim]"
        )

    if resp is not None:
        if resp.status_code == 200:
            try:
                payload = resp.json()
                if not isinstance(payload, dict) or not isinstance(
                    payload.get("models"), list
                ):
                    raise ValueError("unexpected /api/tags payload")
            except Exception:
                console.print(
                    f"  [yellow]Ollama reachable at {escape(host)}, "
                    "but /api/tags returned an unexpected response[/yellow]"
                )
                console.print(
                    "  [dim]hint: check OLLAMA_HOST "
                    "or play without the GM: trail tui --gm-off[/dim]"
                )
            else:
                from .gm import _tag_names

                all_names = _tag_names(resp)
                console.print(f"  [green]Ollama reachable[/green] at {escape(host)}")
                safe_names = ", ".join(escape(str(name)) for name in all_names[:5])
                console.print(f"  Models: {safe_names}")
                # cli-tui-B-05: reachable but the configured game model is missing
                # is a silent failure waiting to happen — name the exact pull.
                if not _model_present(model, all_names):
                    console.print(
                        f"  [yellow]model '{escape(model)}' not found[/yellow] "
                        f"-- run: ollama pull {escape(model)}"
                    )
        else:
            console.print(f"  [yellow]Ollama returned {resp.status_code}[/yellow]")
            console.print(
                "  [dim]hint: the GM is optional -- play with --gm-off[/dim]"
            )

    # F-6af2cd01: event-library count, voice extra import/liveness, xrpl extra
    # present/absent, tui.tcss. Non-failing probes — skip/degraded lines and
    # the extra to install, matching the GM-optional hint. Do not start() the
    # voice worker and do not save_game. Not a third __main__.py env hook.
    try:
        from .events import build_event_library

        event_count = len(build_event_library())
        if event_count >= _EVENT_LIBRARY_FLOOR:
            console.print(
                f"  [green]Event library:[/green] {event_count} events"
            )
        else:
            console.print(
                f"  [yellow]Event library:[/yellow] {event_count} events "
                f"(expected >= {_EVENT_LIBRARY_FLOOR}; "
                "data/event_skeletons.json may be missing)"
            )
    except Exception:
        console.print("  [yellow]Event library could not be loaded.[/yellow]")

    try:
        from .backpack import _HAS_XRPL

        if _HAS_XRPL:
            console.print("  [green]xrpl extra present[/green]")
        else:
            console.print("  [yellow]xrpl extra absent[/yellow]")
            console.print(
                "  [dim]hint: pip install "
                f'"{escape("escape-the-valley[xrpl]")}"[/dim]'
            )
    except Exception:
        console.print("  [yellow]xrpl extra absent[/yellow]")
        console.print(
            "  [dim]hint: pip install "
            f'"{escape("escape-the-valley[xrpl]")}"[/dim]'
        )

    try:
        from .voice import VoiceBridge, VoiceConfig

        voice_status = VoiceBridge(VoiceConfig(enabled=False)).status()
        if voice_status.get("installed"):
            available = bool(voice_status.get("available"))
            reason = voice_status.get("last_error") or "unavailable"
            if available and sys.platform != "win32":
                if not (shutil.which("aplay") or shutil.which("ffplay")):
                    available = False
                    reason = "no audio player found (aplay/ffplay)"
            if available:
                console.print("  [green]voice extra present[/green] (live)")
            else:
                console.print(
                    f"  [yellow]voice extra present but not live:[/yellow] "
                    f"{escape(str(reason))}"
                )
        else:
            console.print("  [yellow]voice extra absent[/yellow]")
            console.print(
                "  [dim]hint: pip install "
                f'"{escape("escape-the-valley[voice]")}"[/dim]'
            )
    except Exception:
        console.print("  [yellow]voice extra absent[/yellow]")
        console.print(
            "  [dim]hint: pip install "
            f'"{escape("escape-the-valley[voice]")}"[/dim]'
        )

    try:
        from pathlib import Path

        from .tui_app import _resolve_css_path

        css_path = Path(_resolve_css_path())
        if css_path.is_file():
            console.print("  [green]TUI stylesheet found:[/green] tui.tcss")
        else:
            console.print(
                "  [yellow]TUI stylesheet missing:[/yellow] tui.tcss"
            )
    except Exception:
        console.print("  [yellow]TUI stylesheet missing:[/yellow] tui.tcss")

    console.print()


@app.command()
def tui(
    ctx: typer.Context,
    seed: int | None = typer.Option(
        None, "--seed", "-s", help="RNG seed for new run",
    ),
    profile: str = typer.Option(
        "fireside",
        "--gm-profile",
        "-p",
        help="GM personality: chronicler, fireside, lantern",
    ),
    weirdness: int = typer.Option(
        2, "--weirdness", "-w", help="Weirdness level 0-3",
    ),
    resume: bool = typer.Option(
        False, "--continue", help="Resume saved game",
    ),
    gm_off: bool = typer.Option(
        False, "--gm-off", help="Disable Ollama GM",
    ),
    model: str = typer.Option(
        "llama3.2", "--model", "-m", help="Ollama model name",
    ),
    voice: bool = typer.Option(
        False, "--voice", help="Enable voice narration",
    ),
    voice_pace: str = typer.Option(
        "normal", "--voice-pace",
        help="Voice pacing: fast, normal, slow",
    ),
    callouts: str = typer.Option(
        "verbose", "--callouts",
        help="Warning detail: verbose or minimal",
    ),
) -> None:
    """Launch the full-screen Textual UI."""
    from .gm import GMConfig
    from .step_engine import StepEngine
    from .tui_app import LedgerTrailApp
    from .voice import VoiceConfig, VoicePace

    callouts = callouts.lower()
    if callouts not in ("verbose", "minimal"):
        console.print("[red]--callouts must be 'verbose' or 'minimal'[/red]")
        raise typer.Exit(1)

    try:
        pace = VoicePace(voice_pace.lower())
    except ValueError:
        console.print(
            f"[red]Unknown voice pace: {escape(voice_pace)}. "
            "Use fast, normal, or slow.[/red]"
        )
        raise typer.Exit(1) from None

    if resume:
        ignored = [
            flag
            for param, flag in (
                ("seed", "--seed"),
                ("profile", "--gm-profile"),
                ("weirdness", "--weirdness"),
            )
            if getattr(ctx.get_parameter_source(param), "name", "") == "COMMANDLINE"
        ]
        if ignored:
            console.print(
                f"[yellow]Note: {', '.join(ignored)} only apply when starting a new run "
                "(ignored with --continue).[/yellow]"
            )
        state = _require_save(no_save_msg="No saved game. Use 'trail tui' to start new.")
        if state.game_over:
            console.print(
                "[yellow]Run is over. "
                "Use 'trail tui' for a new one.[/yellow]"
            )
            raise typer.Exit(0)
        state.callout_level = callouts
    else:
        # Parse + validate GM profile (mirrors `new`) so the documented
        # `trail tui --gm-profile <name>` works and a TUI player can pick a
        # grounded run (weirdness 0-1) per the D2 gate.
        try:
            gm_profile = GMProfile(profile.lower())
        except ValueError:
            console.print(
                f"[red]Unknown profile: {escape(profile)}. "
                "Use chronicler, fireside, or lantern.[/red]"
            )
            raise typer.Exit(1) from None

        if has_save():
            if not typer.confirm(
                "A saved game exists. Start a new one? (old save will be lost)"
            ):
                raise typer.Exit(0)

        weirdness = max(0, min(3, weirdness))
        state = create_new_run(
            seed=seed,
            gm_profile=gm_profile,
            weirdness_level=weirdness,
        )
        state.callout_level = callouts

    gm_config = GMConfig(
        host=os.environ.get(
            "OLLAMA_HOST", "http://localhost:11434",
        ),
        model=model,
        enabled=not gm_off,
    )

    # Always carry validated voice_pace so toggling Voice ON later honors it.
    voice_config = VoiceConfig(
        enabled=voice,
        pace=pace,
        profile=state.gm_profile.value,
    )

    engine = StepEngine(state, gm_config)
    try:
        LedgerTrailApp(
            engine=engine, voice_config=voice_config, resumed=resume,
        ).run()
    finally:
        close_fn = getattr(engine, "close", None)
        if callable(close_fn):
            close_fn()


@app.command()
def version() -> None:
    """Show version."""
    # Human-friendly title, but the parseable token comes from the shared
    # helper so all three version surfaces agree (cli-tui-006).
    console.print(f"Escape the Valley: Ledger Trail ({_version_string()})")


@app.command()
def licenses() -> None:
    """Show license and third-party notices."""
    _emit_licenses_text()


def _gm_diagnostics(model: str) -> dict:
    """Probe the GM and return its reliability counters (gm-B-03 consumer).

    GMClient.stats is per-process accounting (attempts / successes / why a
    call didn't produce usable JSON). The `stats` command reads a save, so it
    has no live engine — the counters are this-process zeros, surfaced
    honestly alongside a fresh reachability probe so 'stats --gm' answers
    'can the GM be reached, and what is the shape of its reliability signal?'.
    """
    from .gm import GMClient, GMConfig

    client = GMClient(GMConfig(
        host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"),
        model=model,
    ))
    try:
        reachable = client.is_available()
        return {
            "host": client.config.host,
            "model": client.config.model,
            "reachable": reachable,
            "session_counters": dict(client.stats),
        }
    finally:
        client.close()


@app.command()
def stats(
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
    gm: bool = typer.Option(
        False, "--gm",
        help="Include GM reachability + session reliability counters",
    ),
    model: str = typer.Option(
        "llama3.2", "--model", "-m", help="GM model to probe with --gm",
    ),
) -> None:
    """Show run statistics from the current save."""
    state = _require_save(
        no_save_msg="No saved game found.",
        no_save_exit=0,
        no_save_style="dim",
    )

    alive = state.party.alive_count
    total = len(state.party.members)
    journal_count = len(state.journal)
    events_seen = len(state.recent_event_tags)
    memories = len(state.memory_cards)
    twists = len(state.twists)

    data = {
        "run_id": state.run_id,
        "seed": state.seed,
        "day": state.day,
        "time_of_day": (
            state.time_of_day.value
            if hasattr(state.time_of_day, "value")
            else str(state.time_of_day)
        ),
        "party_alive": alive,
        "party_total": total,
        "distance_traveled": state.distance_traveled,
        "distance_remaining": state.distance_remaining,
        "total_distance": state.total_distance,
        "game_over": state.game_over,
        "victory": state.victory,
        "gm_profile": (
            state.gm_profile.value
            if hasattr(state.gm_profile, "value")
            else str(state.gm_profile)
        ),
        "journal_entries": journal_count,
        "events_seen": events_seen,
        "memory_cards": memories,
        "twists": twists,
        "wagon_condition": state.wagon.condition,
    }

    # gm-B-03 consumer: surface the GMClient reliability counters on request.
    gm_diag = _gm_diagnostics(model) if gm else None
    if gm_diag is not None:
        data["gm"] = gm_diag

    with _handle_broken_pipe():
        if json_output:
            import json
            console.print(json.dumps(data, indent=2))
        else:
            console.print("[bold]Run Statistics[/bold]\n")
            console.print(f"  Run:       {escape(str(state.run_id))} (seed {state.seed})")
            console.print(
                f"  Day:       {data['day']} ({escape(str(data['time_of_day']))})"
            )
            console.print(f"  Party:     {alive}/{total} alive")
            pct = (
                (state.distance_traveled / state.total_distance * 100)
                if state.total_distance
                else 0
            )
            console.print(
                f"  Distance:  {state.distance_traveled}/{state.total_distance} "
                f"({pct:.0f}%)"
            )
            console.print(f"  Wagon:     {state.wagon.condition}% condition")
            console.print(f"  GM:        {escape(str(data['gm_profile']))}")
            console.print(f"  Journal:   {journal_count} entries")
            console.print(f"  Memories:  {memories} cards")
            console.print(f"  Twists:    {twists}")
            if state.game_over:
                outcome = "Victory!" if state.victory else f"Defeated: {state.cause_of_death}"
                console.print(f"  Outcome:   {escape(outcome)}")
            if gm_diag is not None:
                reach = (
                    "[green]reachable[/green]" if gm_diag["reachable"]
                    else "[yellow]unreachable[/yellow]"
                )
                console.print(
                    f"  GM host:   {escape(str(gm_diag['host']))} "
                    f"({escape(str(gm_diag['model']))}) — {reach}"
                )
                c = gm_diag["session_counters"]
                console.print(
                    "  GM calls (this session): "
                    f"{c['attempts']} attempts, {c['successes']} ok, "
                    f"{c['json_rejects']} json-reject, "
                    f"{c['tone_rejects']} tone-reject, "
                    f"{c['timeouts']} timeout, "
                    f"{c['connect_errors']} connect-err"
                )
            console.print()


@app.command()
def postcard(
    save: bool = typer.Option(
        False, "--save",
        help="Also write the postcard to .trail/postcard-<run_id>.txt",
    ),
) -> None:
    """Print the end-of-run postcard (trail ledger / XRPL receipts).

    A run that used the Ledger Backpack shows on-ledger receipts; otherwise the
    plain trail ledger. With --save it is also written to a plain-text file
    you can hand to a friend.
    """
    state = _require_save(
        no_save_msg="No saved game found.",
        no_save_exit=0,
        no_save_style="dim",
    )

    lines = _postcard_lines(state)
    with _handle_broken_pipe():
        for ln in lines:
            console.print(ln, markup=False)

        if save:
            path = write_postcard_file(state, lines)
            console.print()
            console.print(f"[green]Saved to {escape(str(path))}[/green]")


# ── Ledger subcommands ──────────────────────────────────────────

ledger_app = typer.Typer(name="ledger", help="Ledger Backpack commands")
app.add_typer(ledger_app)


@ledger_app.command(name="status")
def ledger_status() -> None:
    """Show backpack status."""
    state = _require_save()

    from .backpack import BackpackManager, _shorten_address
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        console.print(mgr.status_line(state))

        bp = state.backpack
        if bp.enabled:
            addr = _shorten_address(bp.wallet_address) if bp.wallet_address else "?"
            console.print(f"  Address: {escape(addr)}")
            console.print(f"  Settlements: {len(bp.settlements)}")
            console.print(f"  Pending: {len(bp.pending_settlements)}")
    finally:
        mgr.close()


@ledger_app.command(name="enable")
def ledger_enable() -> None:
    """Enable the Ledger Backpack."""
    state = _require_save()

    if state.backpack.enabled:
        console.print("[yellow]Backpack already enabled.[/yellow]")
        raise typer.Exit(0)

    from .backpack import BackpackManager
    from .backpack_models import has_partial_backpack_setup
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        result = _run_with_spinner(
            "Enabling Ledger Backpack on XRPL Testnet...",
            lambda: mgr.enable(state),
        )
    finally:
        mgr.close()

    if result.success:
        save_game(state)
        console.print(f"[green]{escape(result.message)}[/green]")
        console.print(f"  Wallet: {escape(str(result.wallet_address))}")
    else:
        if has_partial_backpack_setup(state.backpack):
            save_game(state)
        console.print(f"[red]{escape(result.message)}[/red]")
        _emit_failure_hint(
            getattr(result, "error_kind", ""),
            "Try again at the next town: trail ledger enable",
        )
        raise typer.Exit(1)


@ledger_app.command(name="disable")
def ledger_disable() -> None:
    """Disable the Ledger Backpack."""
    state = _require_save()

    if not state.backpack.enabled:
        console.print("[yellow]Backpack already disabled.[/yellow]")
        raise typer.Exit(0)

    from .backpack import BackpackManager
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        mgr.disable(state)
    finally:
        mgr.close()
    save_game(state)
    console.print("Ledger Backpack disabled. Wallet kept for re-enable.")


@ledger_app.command(name="settle")
def ledger_settle() -> None:
    """Manually settle a checkpoint."""
    state = _require_save()

    if not state.backpack.enabled:
        console.print("[yellow]Backpack not enabled. Run: trail ledger enable[/yellow]")
        raise typer.Exit(1)

    from .backpack import BackpackManager
    from .save import save_game

    # Find current location name
    location = "Unknown"
    for n in state.map_nodes:
        if n.node_id == state.location_id:
            location = n.name
            break

    mgr = BackpackManager(persist=save_game)
    try:
        result = _run_with_spinner(
            f"Settling checkpoint at {escape(location)}...",
            lambda: mgr.settle(state, location),
        )
    finally:
        mgr.close()

    if result.success:
        save_game(state)
        console.print(f"[green]{escape(result.message)}[/green]")
    else:
        err_kind = getattr(result, "error_kind", "")
        if err_kind not in ("extra_missing", "missing_secrets", "not_enabled"):
            save_game(state)
        # cli-tui-003: surface settlement failure via a non-zero exit so
        # automation can detect it (was exit 0 with only a red line).
        console.print(f"[red]{escape(result.message)}[/red]")
        _emit_failure_hint(
            err_kind,
            "The checkpoint is queued; retry later: trail ledger reconcile",
        )
        raise typer.Exit(1)


@ledger_app.command(name="reconcile")
def ledger_reconcile() -> None:
    """Retry all pending settlements from network failures."""
    state = _require_save()

    if not state.backpack.enabled:
        console.print("[yellow]Backpack not enabled. Run: trail ledger enable[/yellow]")
        raise typer.Exit(1)

    pending_count = len(state.backpack.pending_settlements)
    if pending_count == 0:
        console.print("[green]Nothing to reconcile. All checkpoints settled.[/green]")
        raise typer.Exit(0)

    from .backpack import _MISSING_SECRETS_MSG, BackpackManager
    from .backpack_models import XRPL_EXTRA_MISSING_MSG
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        _run_with_spinner(
            f"Retrying {pending_count} pending settlement(s)...",
            lambda: mgr._retry_pending(state),
        )
    finally:
        mgr.close()

    if mgr.missing_account:
        # The save's account is gone from the ledger: a Testnet reset. Nothing
        # was sent, and retrying later won't help, so say why instead of
        # "network may be down".
        save_game(state)
        console.print(
            f"[yellow]This save's account {escape(mgr.missing_account)} is not on the "
            "XRPL Testnet any more. The Testnet is wiped from time to time, and "
            "a wipe deletes every account, so these checkpoints can't be settled "
            "there. Nothing was sent; your supplies are correct locally.[/yellow]"
        )
        raise typer.Exit(1)

    retry_err = getattr(mgr, "last_retry_error_kind", "")
    if retry_err == "extra_missing":
        console.print(f"[red]{escape(XRPL_EXTRA_MISSING_MSG)}[/red]")
        raise typer.Exit(1)
    if retry_err == "missing_secrets":
        console.print(f"[red]{escape(_MISSING_SECRETS_MSG)}[/red]")
        _emit_failure_hint("missing_secrets", "")
        raise typer.Exit(1)

    remaining = len(state.backpack.pending_settlements)
    settled = pending_count - remaining
    save_game(state)

    if remaining == 0:
        console.print(f"[green]Reconciled {settled} checkpoint(s). All clear.[/green]")
    else:
        # cli-tui-003: settlements still pending after the retry is a failure
        # automation must see — exit non-zero (was exit 0 with a yellow line).
        console.print(
            f"[yellow]Settled {settled}, {remaining} still pending. "
            f"Network may be down — try again later.[/yellow]"
        )
        _network_hint("Run again when the testnet recovers: trail ledger reconcile")
        raise typer.Exit(1)


@ledger_app.command(name="proof")
def ledger_proof() -> None:
    """Proof the loaded save's receipts (PASS/FAIL/INCONCLUSIVE)."""
    state = _require_save()

    from .ledger_proof import proof_player_save

    result = _run_with_spinner(
        "Checking XRPL ledger receipts...",
        lambda: proof_player_save(state),
    )
    console.print(result.markdown, markup=False)
    if result.verdict == "FAIL":
        raise typer.Exit(1)
    if result.verdict == "INCONCLUSIVE":
        raise typer.Exit(2)


@ledger_app.command(name="wallet")
def ledger_wallet() -> None:
    """Show wallet info."""
    state = _require_save()

    from .backpack import BackpackManager
    from .backpack_models import XRPL_EXTRA_PIP
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        info = _run_with_spinner(
            "Checking XRPL wallet balances...",
            lambda: mgr.wallet_info(state),
        )
    finally:
        mgr.close()

    if info.get("status") == "No wallet":
        console.print("[dim]No wallet. Enable backpack first.[/dim]")
        raise typer.Exit(0)

    console.print(f"  Address: {escape(str(info.get('address', '?')))}")
    console.print(f"  Issuer: {escape(str(info.get('issuer', '?')))}")
    console.print(f"  Trust lines: {'Yes' if info.get('trust_lines') else 'No'}")
    console.print(f"  Settlements: {info.get('settlements', 0)}")
    console.print(f"  Pending: {info.get('pending', 0)}")

    balances = info.get("balances", {})
    if balances:
        console.print("  Balances:")
        for code, amount in balances.items():
            console.print(f"    {escape(str(code))}: {amount}")
    elif info.get("extra_missing"):
        console.print(
            "  [yellow]Balances: unavailable (xrpl extra missing).[/yellow] "
            f"Install with: {escape(XRPL_EXTRA_PIP)}"
        )
    elif info.get("account_missing"):
        console.print(
            "  Balances: this account is not on the XRPL Testnet any more "
            "(the Testnet was most likely reset)."
        )
    elif info.get("balances_error"):
        console.print(
            "  [yellow]Balances: unavailable (couldn't reach the ledger)[/yellow]"
        )


# ── Parcel subcommands ──────────────────────────────────────────

parcel_app = typer.Typer(name="parcel", help="Parcel commands")
app.add_typer(parcel_app)


@parcel_app.command(name="send")
def parcel_send(
    address: str = typer.Argument(help="Recipient XRPL wallet address"),
    supply: str = typer.Argument(help="Supply type: food, water, meds, ammo, parts"),
    amount: int = typer.Argument(help="Amount to send"),
) -> None:
    """Send supplies to another traveler via XRPL."""
    state = _require_save()

    if not state.backpack.enabled:
        console.print("[red]Ledger Backpack not enabled. Run: trail ledger enable[/red]")
        raise typer.Exit(1)

    # Validate the recipient address shape BEFORE any network round-trip
    # (cli-tui-002). A garbage address otherwise wastes a testnet submit and
    # comes back as an unstructured success=False.
    if not _is_valid_recipient(address):
        console.print(
            "[red]ERR_BAD_ADDRESS: '"
            f"{escape(address)}' is not a valid XRPL classic address.[/red]"
        )
        console.print(
            "[dim]hint: a classic address starts with 'r' and is 25-35 "
            "base58 chars. Get a friend's via: trail wallet share[/dim]"
        )
        raise typer.Exit(1)

    from .backpack import BackpackManager
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        result = _run_with_spinner(
            f"Sending {amount} {escape(supply)} to {escape(address[:8])}...",
            lambda: mgr.send_parcel(state, address, supply.lower(), amount),
        )
    finally:
        mgr.close()

    if result.success:
        save_game(state)
        console.print(f"[green]{escape(result.message)}[/green]")
    else:
        console.print(f"[red]{escape(result.message)}[/red]")
        _emit_failure_hint(
            getattr(result, "error_kind", ""),
            "Confirm the address with 'trail wallet share' and retry: "
            f"trail parcel send {escape(address[:8])}... {escape(supply)} {amount}",
        )
        raise typer.Exit(1)


@parcel_app.command(name="list")
def parcel_list() -> None:
    """List received parcels."""
    state = _require_save()

    if not state.backpack.parcels:
        console.print("[dim]No parcels received.[/dim]")
        return

    for p in state.backpack.parcels:
        refused = p.parcel_id.startswith("refused:")
        if p.accepted:
            status = "accepted"
        elif refused:
            status = "refused"
        else:
            status = "pending"
        contents = ", ".join(f"{v} {k}" for k, v in p.contents.items())
        sender_short = p.sender[:8] + "..." if len(p.sender) > 12 else p.sender
        # Rich reads a bare "[pending]" as markup and drops it (#30 D2):
        # escape the opening bracket. The id is what `parcel accept` needs
        # (#30 D3), so show it on pending parcels.
        id_part = f" id {p.parcel_id}" if status == "pending" else ""
        console.print(
            f"  \\[{status}] From {escape(sender_short)}: {escape(contents)} "
            f"(day {p.day_received}){escape(id_part)}"
        )


@parcel_app.command(name="accept")
def parcel_accept(
    parcel_id: str = typer.Argument(help="Parcel ID to accept"),
) -> None:
    """Accept a pending parcel."""
    state = _require_save()

    pending = [
        p for p in state.backpack.parcels
        if not p.accepted and not p.parcel_id.startswith("refused:")
    ]
    parcel = next((p for p in pending if p.parcel_id == parcel_id), None)
    if parcel is None and parcel_id:
        # A unique id prefix is enough (#30 D3).
        matches = [p for p in pending if p.parcel_id.startswith(parcel_id)]
        if len(matches) > 1:
            console.print(
                f"[red]'{escape(parcel_id)}' matches {len(matches)} parcels; "
                "give more of the id.[/red]"
            )
            raise typer.Exit(1)
        if matches:
            parcel = matches[0]

    if parcel is None:
        console.print("[red]Parcel not found or already accepted.[/red]")
        raise typer.Exit(1)

    from .backpack import BackpackManager, format_accepted_parcel
    from .save import save_game

    mgr = BackpackManager(persist=save_game)
    try:
        accepted = mgr.accept_parcel(parcel, state)
    finally:
        mgr.close()
    if not accepted:
        console.print("[red]Parcel not found or already accepted.[/red]")
        raise typer.Exit(1)
    save_game(state)

    summary = format_accepted_parcel(parcel.contents)
    console.print(f"[green]Parcel accepted: {escape(summary)}[/green]")


@parcel_app.command(name="sent")
def parcel_sent() -> None:
    """List parcels you've sent to other travelers."""
    state = _require_save()

    sent = state.backpack.sent_parcels
    if not sent:
        console.print("[dim]No parcels sent yet.[/dim]")
        return

    for sp in sent:
        addr_short = sp.recipient[:8] + "..." if len(sp.recipient) > 12 else sp.recipient
        txid_short = sp.txid[:12] + "..." if sp.txid else "pending"
        console.print(
            f"  To {escape(addr_short)}: {sp.amount} {escape(sp.supply)} "
            f"(day {sp.day_sent}) [{escape(txid_short)}]"
        )


# ── Wallet subcommands ────────────────────────────────────────

wallet_app = typer.Typer(name="wallet", help="Wallet commands")
app.add_typer(wallet_app)


@wallet_app.command(name="share")
def wallet_share() -> None:
    """Print your wallet address for trading with other travelers."""
    state = _require_save()

    addr = state.backpack.wallet_address
    if not addr:
        console.print("[red]No wallet. Enable backpack first: trail ledger enable[/red]")
        raise typer.Exit(1)

    console.print()
    console.print("[bold]Your Trail Address[/bold]")
    console.print(f"  {addr}")
    console.print()
    console.print("[dim]Share this with another traveler so they can send you supplies.[/dim]")
    console.print(f"[dim]They run: trail parcel send {addr} food 10[/dim]")


if __name__ == "__main__":
    app()
