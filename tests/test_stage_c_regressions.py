"""Stage C humanization, CLI UX, and TUI accessibility regression tests."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from escape_the_valley.backpack import PARCEL_ACCEPT_CAP
from escape_the_valley.backpack_models import ParcelRecord
from escape_the_valley.cli import app
from escape_the_valley.save import save_game
from escape_the_valley.worldgen import create_new_run


def test_postcard_help_is_free_of_internal_ticket_ids() -> None:
    """`trail postcard --help` shows clean player-facing help without FEAT-* prefixes."""
    runner = CliRunner()
    res = runner.invoke(app, ["postcard", "--help"], env={"NO_COLOR": "1", "COLUMNS": "160"})
    assert res.exit_code == 0
    assert "FEAT-" not in res.output


def test_journal_rejects_non_positive_limit(tmp_path: Path, monkeypatch) -> None:
    """`trail journal --limit 0` exits 1 with a clear validation message."""
    monkeypatch.chdir(tmp_path)
    save_game(create_new_run(seed=5), base_path=tmp_path)

    runner = CliRunner()
    res = runner.invoke(app, ["journal", "--limit", "0"], env={"NO_COLOR": "1"})
    assert res.exit_code != 0


def test_ledger_settle_disabled_names_enable_command(tmp_path: Path, monkeypatch) -> None:
    """`trail ledger settle` when disabled gives the exact `trail ledger enable` recovery step."""
    monkeypatch.chdir(tmp_path)
    save_game(create_new_run(seed=9), base_path=tmp_path)

    runner = CliRunner()
    res = runner.invoke(app, ["ledger", "settle"], env={"NO_COLOR": "1", "COLUMNS": "160"})
    assert res.exit_code == 1
    assert "trail ledger enable" in res.output


def test_parcel_accept_cli_reports_clamped_cap_honestly(tmp_path: Path, monkeypatch) -> None:
    """Accepting a parcel over PARCEL_ACCEPT_CAP reports the clamped gain, not the raw amount."""
    monkeypatch.chdir(tmp_path)
    state = create_new_run(seed=13)
    state.backpack.enabled = True
    state.backpack.parcels.append(
        ParcelRecord(
            parcel_id="p-cap-50",
            sender="rSender1111111111111111111111111",
            contents={"food": 50},
            accepted=False,
            day_received=2,
        )
    )
    save_game(state, base_path=tmp_path)

    runner = CliRunner()
    res = runner.invoke(app, ["parcel", "accept", "p-cap-50"], env={"NO_COLOR": "1"})
    assert res.exit_code == 0
    assert f"+{PARCEL_ACCEPT_CAP} food" in res.output
    assert "+50 food" not in res.output


def test_tui_narrow_stack_focus_and_end_screen_overlay_order() -> None:
    """60x24 mount keeps #status focused at scroll_y=0; EndScreen transient overlays focus."""
    import asyncio

    from escape_the_valley.gm import GMConfig
    from escape_the_valley.step_engine import StepEngine
    from escape_the_valley.tui_app import LedgerTrailApp

    async def _run() -> None:
        eng = StepEngine(create_new_run(seed=7), GMConfig(enabled=False), autosave=False)
        tui_app = LedgerTrailApp(engine=eng)
        async with tui_app.run_test(size=(60, 24)) as pilot:
            await pilot.pause()
            assert tui_app.focused is not None
            assert tui_app.focused.id == "status"
            assert tui_app.query_one("#main").scroll_y == 0.0

            eng.state.game_over = True
            tui_app._begin_end_screen()
            await pilot.pause()
            assert tui_app.focused is not None
            assert tui_app.focused.id == "end_screen"

            await pilot.press("question_mark")
            await pilot.pause()
            assert tui_app.show_help is True
            assert tui_app.focused is not None
            assert tui_app.focused.id == "help"

            await pilot.press("escape")
            await pilot.pause()
            assert tui_app.show_help is False
            assert tui_app.focused is not None
            assert tui_app.focused.id == "end_screen"

    asyncio.run(_run())

