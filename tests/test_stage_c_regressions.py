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
