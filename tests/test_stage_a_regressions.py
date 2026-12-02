"""Stage A regression tests across physics, save, backpack, UI, and CLI."""

from __future__ import annotations

import io
import json
from pathlib import Path

from rich.console import Console

from escape_the_valley import ui
from escape_the_valley.backpack import BackpackManager, _extract_first_memo_data
from escape_the_valley.backpack_models import (
    ParcelRecord,
    SettlementRecord,
    unsettled_supply_deltas,
)
from escape_the_valley.cli import write_postcard_file
from escape_the_valley.models import (
    Condition,
    JournalEntry,
    SeededRNG,
    Trait,
)
from escape_the_valley.physics import check_health_effects
from escape_the_valley.save import _state_to_dict, load_game, save_game
from escape_the_valley.worldgen import create_new_run


def test_dead_from_starvation_does_not_burn_healer_meds() -> None:
    """A sick settler killed by starvation/dehydration must not be healed from 0 HP."""
    state = create_new_run(seed=42)
    victim = state.party.members[0]
    healer = state.party.members[1]
    victim.condition = Condition.SICK
    victim.health = 4
    healer.traits = [Trait.HEALER]
    healer.health = 100
    state.supplies.food = 0
    state.supplies.water = 0
    state.supplies.meds = 3

    effects = check_health_effects(state, SeededRNG(7))

    assert not victim.is_alive()
    assert victim.health == 0
    assert state.supplies.meds == 3
    assert any(e.get("member") == victim.name and e.get("type") == "died" for e in effects)
    assert not any(e.get("member") == victim.name and e.get("type") == "healed" for e in effects)


def test_unsettled_supply_deltas_excludes_queued_pending_settlements() -> None:
    """Consecutive offline checkpoints must not double-count earlier pending deltas."""
    state = create_new_run(seed=11)
    bp = state.backpack
    bp.enabled = True
    bp.last_settled_supplies = {
        "food": 50,
        "water": 50,
        "meds": 5,
        "ammo": 20,
        "parts": 4,
    }
    # Checkpoint 1 queued food -10, water -8 while offline.
    bp.pending_settlements.append(
        SettlementRecord(day=5, location="Town A", deltas={"food": -10, "water": -8})
    )
    # By Checkpoint 2, supplies are at food 34, water 42, parts 3.
    state.supplies.food = 34
    state.supplies.water = 42
    state.supplies.meds = 5
    state.supplies.ammo = 20
    state.supplies.parts = 3

    assert unsettled_supply_deltas(state) == {"food": -6, "parts": -1}


def test_extract_first_memo_data_handles_malformed_shapes() -> None:
    """Malformed XRPL Memos shapes return None instead of raising AttributeError/TypeError."""
    assert _extract_first_memo_data({}) is None
    assert _extract_first_memo_data({"Memos": "not-a-list"}) is None
    assert _extract_first_memo_data({"Memos": [None]}) is None
    assert _extract_first_memo_data({"Memos": [{"Memo": "bad"}]}) is None
    assert _extract_first_memo_data({"Memos": [{"Memo": {"MemoData": 123}}]}) is None
    assert (
        _extract_first_memo_data({"Memos": [{"Memo": {"MemoData": "deadbeef"}}]})
        == "deadbeef"
    )


def test_accept_parcel_rejects_refused_or_already_accepted_parcel() -> None:
    """Refused parcels (parcel_id starting with 'refused:') cannot credit supplies."""
    state = create_new_run(seed=19)
    mgr = BackpackManager()
    before_food = state.supplies.food

    refused = ParcelRecord(
        parcel_id="refused:tx123",
        sender="rSender1111111111111111111111111",
        contents={"food": 15},
        accepted=False,
    )
    mgr.accept_parcel(refused, state)
    assert state.supplies.food == before_food
    assert not refused.accepted


def test_save_roundtrip_last_settle_failed_and_default_omission(tmp_path: Path) -> None:
    """last_settle_failed is omitted when False (oracle-safe) and persisted when True."""
    state = create_new_run(seed=23)
    raw_default = _state_to_dict(state)
    assert "last_settle_failed" not in raw_default["backpack"]

    state.backpack.last_settle_failed = True
    state.backpack.wallet_secret = "sEdFakeTestWalletSecret"
    save_game(state, base_path=tmp_path)

    save_dir = tmp_path / ".trail"
    assert list(save_dir.glob("*.tmp")) == []
    saved_json = json.loads((save_dir / "run.json").read_text(encoding="utf-8"))
    assert saved_json["backpack"]["last_settle_failed"] is True
    assert "wallet_secret" not in saved_json["backpack"]

    loaded = load_game(base_path=tmp_path)
    assert loaded is not None
    assert loaded.backpack.last_settle_failed is True
    assert loaded.backpack.wallet_secret == "sEdFakeTestWalletSecret"


def test_ui_escapes_unbalanced_rich_markup_in_dynamic_text(monkeypatch) -> None:
    """Unbalanced brackets in titles, outcomes, and journal entries do not raise MarkupError."""
    buf = io.StringIO()
    test_console = Console(file=buf, force_terminal=False, width=80)
    monkeypatch.setattr(ui, "console", test_console)

    ui.show_outcome(
        title="Trail [unclosed",
        narration="The wheel hit [red]shale[",
        callout="Watch [the axle",
        deltas={"food[x": -3},
    )
    ui.show_journal(
        [
            JournalEntry(
                day=2,
                location="Cold [Fork",
                event_id="ev_spoke",
                scene_title="Broken [Spoke",
                narration="Spoke cracked [near dusk",
                choice_made="A[1",
                outcome="Repaired [with wire",
            )
        ]
    )
    ui.show_message("Bracket [payload", style="yellow")

    rendered = buf.getvalue()
    assert "Broken [Spoke" in rendered
    assert "Bracket [payload" in rendered


def test_write_postcard_file_sanitizes_traversal_run_id(tmp_path: Path) -> None:
    """Path-traversal sequences in run_id stay confined inside .trail/."""
    state = create_new_run(seed=31)
    state.run_id = "../../outside/pwn"

    out = write_postcard_file(state, lines=["Trail postcard"], base_path=tmp_path)

    assert out.parent.resolve() == (tmp_path / ".trail").resolve()
    assert out.name == "postcard-outside_pwn.txt"
    assert out.read_text(encoding="utf-8") == "Trail postcard\n"


def test_step_engine_pending_event_roundtrip_reload(tmp_path: Path, monkeypatch) -> None:
    """Saving during GamePhase.EVENT reloads straight into EVENT and resolves identically."""
    from escape_the_valley.gm import GMConfig
    from escape_the_valley.step_engine import GamePhase, IntentAction, PlayerIntent, StepEngine

    monkeypatch.chdir(tmp_path)
    state_live = create_new_run(seed=42)
    eng_live = StepEngine(state_live, GMConfig(enabled=False), autosave=True)
    for _ in range(30):
        eng_live.step(PlayerIntent(IntentAction.TRAVEL))
        if eng_live.phase == GamePhase.EVENT:
            break
    assert eng_live.phase == GamePhase.EVENT

    # Reload from the autosaved run.json while in EVENT phase.
    loaded = load_game(base_path=tmp_path)
    assert loaded is not None
    assert loaded.pending_event is not None

    eng_reloaded = StepEngine(loaded, GMConfig(enabled=False), autosave=False)
    assert eng_reloaded.phase == GamePhase.EVENT
    assert [c.id for c in eng_reloaded.msgs.event_choices] == [
        c.id for c in eng_live.msgs.event_choices
    ]

    eng_live.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))
    eng_reloaded.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))
    assert eng_reloaded.phase == eng_live.phase
    assert _state_to_dict(eng_reloaded.state) == _state_to_dict(eng_live.state)


def test_outcome_response_normalizes_non_string_callout() -> None:
    """Non-string callout payloads coerce safely to str so show_outcome never raises TypeError."""
    from escape_the_valley.gm import OutcomeResponse

    resp = OutcomeResponse.from_dict(
        {
            "outcome_title": "Cracked Axle",
            "outcome_narration": "You lash the axle with rawhide.",
            "callout": ["Lost 1 rope.", "Delayed half a day."],
            "memory_proposals": [],
        }
    )
    assert isinstance(resp.callout, str)


def test_cli_postcard_and_ledger_settle_failure_persist_and_escape(
    tmp_path: Path, monkeypatch
) -> None:
    """postcard renders unmatched Rich brackets safely; failed ledger settle saves pending state."""
    from typer.testing import CliRunner

    from escape_the_valley.backpack import SettlementResult
    from escape_the_valley.cli import app

    monkeypatch.chdir(tmp_path)
    state = create_new_run(seed=17)
    state.backpack.enabled = True
    state.journal.append(
        JournalEntry(
            day=1,
            location="Shale [/b] Pass",
            event_id="ev_shale",
            scene_title="Unmatched [/red] tag",
            narration="Text",
            choice_made="A",
            outcome="Done",
        )
    )
    save_game(state, base_path=tmp_path)

    runner = CliRunner()
    res_pc = runner.invoke(app, ["postcard"])
    assert res_pc.exit_code == 0

    def _fail_settle(self, st, loc):
        st.backpack.last_settle_failed = True
        st.backpack.pending_settlements.append(
            SettlementRecord(day=st.day, location=loc, deltas={"food": -4})
        )
        return SettlementResult(success=False, message="offline")

    monkeypatch.setattr(BackpackManager, "settle", _fail_settle)
    monkeypatch.setattr(BackpackManager, "close", lambda self: None)
    res_settle = runner.invoke(app, ["ledger", "settle"])
    assert res_settle.exit_code == 1

    reloaded = load_game(base_path=tmp_path)
    assert reloaded is not None
    assert reloaded.backpack.last_settle_failed is True
    assert len(reloaded.backpack.pending_settlements) == 1


def test_partial_minted_initial_roundtrips_and_omits_when_empty(tmp_path: Path) -> None:
    """Partial Step 4 minted_initial persists on save while empty default omits the key."""
    state = create_new_run(seed=53)
    assert "minted_initial" not in _state_to_dict(state)["backpack"]

    state.backpack.minted_initial = {"food": 50, "water": 50}
    save_game(state, base_path=tmp_path)

    loaded = load_game(base_path=tmp_path)
    assert loaded is not None
    assert loaded.backpack.minted_initial == {"food": 50, "water": 50}


def test_event_choice_preserves_pending_title_and_narration_in_journal() -> None:
    """_handle_event_choice records _pending_event_title/narration rather than blank msgs."""
    from escape_the_valley.gm import GMConfig
    from escape_the_valley.intent import GamePhase, IntentAction, PlayerIntent
    from escape_the_valley.step_engine import StepEngine

    state = create_new_run(seed=42)
    eng = StepEngine(state, GMConfig(enabled=False), autosave=False)
    for _ in range(30):
        eng.step(PlayerIntent(IntentAction.TRAVEL))
        if eng.phase == GamePhase.EVENT:
            break
    assert eng.phase == GamePhase.EVENT
    eng._pending_event_title = "Custom Scene Title"
    eng._pending_event_narration = "Custom scene narration before choice."

    eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))

    event_entries = [e for e in eng.state.journal if e.choice_made]
    assert event_entries
    assert event_entries[-1].scene_title == "Custom Scene Title"
    assert event_entries[-1].narration == "Custom scene narration before choice."


def test_lethal_travel_does_not_open_post_defeat_event() -> None:
    """When travel kills the entire party, StepEngine goes straight to GAME_OVER with no event."""
    from escape_the_valley.gm import GMConfig
    from escape_the_valley.intent import GamePhase, IntentAction, PlayerIntent
    from escape_the_valley.step_engine import StepEngine

    # Control: seed=0 rolls an event on step 1 when the party survives.
    control_state = create_new_run(seed=0)
    control_eng = StepEngine(control_state, GMConfig(enabled=False), autosave=False)
    control_eng.step(PlayerIntent(IntentAction.TRAVEL))
    assert control_eng.phase == GamePhase.EVENT

    state = create_new_run(seed=0)
    state.supplies.food = 0
    state.supplies.water = 0
    for m in state.party.members:
        m.health = 1

    eng = StepEngine(state, GMConfig(enabled=False), autosave=False)
    eng.step(PlayerIntent(IntentAction.TRAVEL))

    assert eng.phase == GamePhase.GAME_OVER
    assert eng.msgs.event_choices == []
    assert eng.state.pending_event is None


