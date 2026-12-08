"""Atheris + deterministic property fuzz harness for Escape the Valley.

Exercises untrusted input boundaries and deterministic engine invariants:
1. Camp action command parser (`resolve_action_choice`)
2. Save and secrets sidecar deserialization + round-trip (`save_game` / `load_game_result`)
3. Event skeleton JSON loader (`load_json_events` / `_convert_profile`)
4. Deterministic trail engine step loop (`StepEngine.step` + `PlayerIntent`)
5. Offline XRPL ledger conservation proof (`reconcile`)

Run under Atheris on Linux::

    python fuzz/fuzz_trail_parsers_and_engine.py -atheris_runs=50000
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

try:
    import atheris
except ImportError:  # pragma: no cover - Windows / macOS fallback
    atheris = None  # type: ignore[assignment]

from fuzz_common import Provider, instrument, main

with instrument(__name__ == "__main__"):
    from escape_the_valley import event_loader
    from escape_the_valley.backpack_models import (
        XRPL_RESOURCES,
        XRPL_TOKEN_MAP,
        SettlementRecord,
    )
    from escape_the_valley.event_loader import _convert_profile, load_json_events
    from escape_the_valley.events import FolkloreType
    from escape_the_valley.gm import GMConfig
    from escape_the_valley.intent import GamePhase, IntentAction, PlayerIntent
    from escape_the_valley.ledger_proof import reconcile
    from escape_the_valley.models import RunState
    from escape_the_valley.resources import RESOURCE_CATALOG
    from escape_the_valley.save import (
        SAVE_DIR,
        SAVE_FILE,
        SECRETS_FILE,
        load_game_result,
        save_game,
    )
    from escape_the_valley.step_engine import StepEngine
    from escape_the_valley.ui import resolve_action_choice
    from escape_the_valley.worldgen import create_new_run

_BASE_CAMP_ACTIONS: list[tuple[str, str]] = [
    ("1", "Travel"),
    ("2", "Rest"),
    ("3", "Hunt"),
    ("4", "Repair wagon"),
    ("5", "Check supplies"),
    ("6", "Change pace"),
    ("7", "View journal"),
    ("Q", "Quit and save"),
]

_FULL_CAMP_ACTIONS: list[tuple[str, str]] = [
    *_BASE_CAMP_ACTIONS[:-1],
    ("8", "Abandon cargo"),
    ("9", "Desperate repair"),
    ("0", "Hard ration"),
    ("Q", "Quit and save"),
]

_ENGINE_ACTIONS: tuple[IntentAction, ...] = (
    IntentAction.TRAVEL,
    IntentAction.REST,
    IntentAction.HUNT,
    IntentAction.REPAIR,
    IntentAction.CHOOSE,
    IntentAction.CHANGE_PACE,
    IntentAction.ABANDON_CARGO,
    IntentAction.DESPERATE_REPAIR,
    IntentAction.HARD_RATION,
)


def _assert_state_invariants(state: RunState) -> None:
    """Assert core game-state invariants hold after any step or load."""
    for res_key, qty in state.supplies.items.items():
        assert qty >= 0, f"supply {res_key} dropped negative: {qty}"
    assert (
        0 <= state.wagon.condition <= 100
    ), f"wagon.condition out of bounds: {state.wagon.condition}"
    assert (
        0 <= state.wagon.animals_health <= 100
    ), f"animals_health out of bounds: {state.wagon.animals_health}"
    assert 0 <= state.party.morale <= 100, f"morale out of bounds: {state.party.morale}"
    for member in state.party.members:
        assert (
            0 <= member.health <= 100
        ), f"member {member.name} health out of bounds: {member.health}"
        if member.health == 0:
            assert member.death_cause, f"dead member {member.name} missing death_cause"


def check_camp_command_parser(data: bytes) -> None:
    """`resolve_action_choice` never raises and only returns offered keys or None."""
    p = Provider(data)
    actions = _FULL_CAMP_ACTIONS if p.bool() else _BASE_CAMP_ACTIONS
    allowed = {key for key, _ in actions}
    raw = p.rest_text()
    resolved = resolve_action_choice(raw, actions)
    assert resolved is None or resolved in allowed, f"unexpected action choice: {resolved!r}"


def check_save_and_secrets_loader(data: bytes, work_dir: Path) -> None:
    """`load_game_result` handles arbitrary raw/JSON bytes cleanly and round-trips valid saves."""
    p = Provider(data)
    trail_dir = work_dir / SAVE_DIR
    trail_dir.mkdir(parents=True, exist_ok=True)
    run_file = trail_dir / SAVE_FILE
    secrets_file = trail_dir / SECRETS_FILE

    if p.bool():
        # Raw untrusted save + sidecar bytes must never crash load_game_result().
        split = p.int_in_range(0, p.remaining())
        raw_save = p.bytes(split)
        raw_secrets = p.rest()
        run_file.write_bytes(raw_save)
        if raw_secrets:
            secrets_file.write_bytes(raw_secrets)
        result = load_game_result(work_dir)
        assert result.reason in ("", "no_save", "corrupt", "incompatible")
        if result.ok:
            assert result.state is not None
            assert result.reason == ""
        else:
            assert result.state is None
            assert result.reason in ("no_save", "corrupt", "incompatible")
            if result.reason == "corrupt":
                assert not run_file.exists(), "corrupt run.json must be quarantined"
    else:
        # Round-trip invariant + secret separation guarantee.
        seed = p.int_in_range(1, 50_000)
        state = create_new_run(seed=seed)
        if p.bool():
            state.backpack.wallet_secret = "sEdTestWalletSecretDoNotLeak"
            state.backpack.issuer_secret = "sEdTestIssuerSecretDoNotLeak"
        eng = StepEngine(state, GMConfig(enabled=False), autosave=False)
        for _ in range(p.int_in_range(0, 4)):
            eng.step(PlayerIntent(p.pick(_ENGINE_ACTIONS), choice_id="A", pace="steady"))
        saved_path = save_game(eng.state, work_dir)
        raw_json_text = saved_path.read_text(encoding="utf-8")
        assert "sEdTestWalletSecretDoNotLeak" not in raw_json_text
        assert "sEdTestIssuerSecretDoNotLeak" not in raw_json_text

        reloaded = load_game_result(work_dir)
        assert reloaded.ok and reloaded.state is not None
        assert reloaded.state.run_id == eng.state.run_id
        assert reloaded.state.seed == eng.state.seed
        assert reloaded.state.day == eng.state.day
        assert reloaded.state.supplies.items == eng.state.supplies.items
        assert reloaded.state.backpack.wallet_secret == eng.state.backpack.wallet_secret
        _assert_state_invariants(reloaded.state)


def _load_events_from_dir(data_dir: Path) -> list:
    orig_dir = event_loader._DATA_DIR
    event_loader._DATA_DIR = data_dir
    try:
        return load_json_events()
    finally:
        event_loader._DATA_DIR = orig_dir


def check_event_loader(data: bytes, data_dir: Path) -> None:
    """`load_json_events` handles arbitrary payloads and enforces catalog & uncanny contracts."""
    p = Provider(data)
    data_dir.mkdir(parents=True, exist_ok=True)
    json_file = data_dir / "event_skeletons.json"
    if p.bool():
        json_file.write_bytes(p.rest())
        events = _load_events_from_dir(data_dir)
        assert isinstance(events, list)
    else:
        band = p.int_in_range(-1, 5)
        n_choices = p.int_in_range(0, 7)
        choices = []
        for idx in range(n_choices):
            profile: dict[str, int | str] = {
                "food": p.int_in_range(-20, 20),
                "water": p.int_in_range(-20, 20),
                "health": p.int_in_range(-40, 20),
                "oil": p.int_in_range(-5, 5),
                "unknown_phantom_resource": p.int_in_range(1, 99),
            }
            if p.bool():
                profile["condition"] = "injured"
            choices.append(
                {
                    "id": f"C{idx}",
                    "prompt_label": p.text(24) or "Hold steady",
                    "intent_action": p.pick(["TRAVEL", "WAIT", "HUNT", "REST", "TRADE"]),
                    "risk_hint": p.text(20),
                    "engine_effect_profile": profile,
                }
            )
        payload = [
            {
                "id": f"fuzz_evt_{p.int_in_range(1, 999)}",
                "title": p.text(30) or "Trail Hazard",
                "tags": [p.pick(["survival", "human", "folklore", "weather"])],
                "weirdness_band": band,
                "severity": p.pick(["low", "medium", "high"]),
                "biomes": [p.pick(["plains", "forest", "desert", "swamp", "alpine", "invalid"])],
                "setup_template": p.text(40) or "The trail narrows ahead.",
                "choices": choices,
            },
            {"title": "missing_id_must_be_skipped"},
        ]
        json_file.write_text(json.dumps(payload), encoding="utf-8")
        loaded = _load_events_from_dir(data_dir)
        assert len(loaded) == 1
        ev = loaded[0]
        assert len(ev.fallback_choices) <= 4
        for outcome in ev.outcome_templates.values():
            for supply_key in outcome.supplies_delta:
                assert supply_key in RESOURCE_CATALOG, f"phantom resource leaked: {supply_key}"
            if band >= 3:
                assert ev.folklore_type == FolkloreType.UNCANNY
                assert "folklore:uncanny" in ev.tags
                assert "uncanny_token_spent" in outcome.special_flags

        direct = _convert_profile(
            {"oil": 2, "bogus_item": 99, "wagon_condition": -5},
            event_id="fuzz_direct",
            costs_uncanny_token=(band >= 3),
        )
        assert "bogus_item" not in direct.supplies_delta
        assert direct.supplies_delta.get("lantern_oil") == 2


def check_step_engine_invariants(data: bytes) -> None:
    """Deterministic `StepEngine` preserves state bounds and replay determinism."""
    p = Provider(data)
    seed = p.int_in_range(1, 100_000)
    steps = p.int_in_range(1, 16)
    intents: list[PlayerIntent] = []
    for _ in range(steps):
        act = p.pick(_ENGINE_ACTIONS)
        choice = p.pick(["A", "B", "C", "D", "X", ""])
        pace = p.pick(["slow", "steady", "hard", "invalid", ""])
        intents.append(PlayerIntent(action=act, choice_id=choice, pace=pace))

    eng1 = StepEngine(create_new_run(seed=seed), GMConfig(enabled=False), autosave=False)
    eng2 = StepEngine(create_new_run(seed=seed), GMConfig(enabled=False), autosave=False)

    for intent in intents:
        eng1.step(intent)
        eng2.step(intent)
        _assert_state_invariants(eng1.state)
        assert eng1.phase in tuple(GamePhase)

    assert eng1.state.day == eng2.state.day
    assert eng1.state.distance_traveled == eng2.state.distance_traveled
    assert eng1.state.supplies.items == eng2.state.supplies.items
    assert eng1.state.wagon.condition == eng2.state.wagon.condition
    assert eng1.state.party.morale == eng2.state.party.morale


def check_ledger_reconcile(data: bytes) -> None:
    """`reconcile` enforces conservation, balance equality, pending empty, and memo prefixes."""
    p = Provider(data)
    run_id = f"run{p.int_in_range(1, 999)}"
    seed = p.int_in_range(1, 9999)
    minted = {res: p.int_in_range(0, 100) for res in sorted(XRPL_RESOURCES)}
    running = dict(minted)

    n_settlements = p.int_in_range(0, 5)
    settlements: list[SettlementRecord] = []
    tamper_memo = p.bool()
    for idx in range(n_settlements):
        day = idx + 1
        deltas: dict[str, int] = {}
        for res in sorted(XRPL_RESOURCES):
            delta = p.int_in_range(-min(20, running[res]), 20)
            running[res] += delta
            if delta != 0:
                deltas[res] = delta
        memo = (
            f"WRONG|RUN:{run_id}|DAY:{day}"
            if (tamper_memo and idx == 0)
            else f"TRAIL|RUN:{run_id}|DAY:{day}"
        )
        settlements.append(
            SettlementRecord(
                day=day,
                location="Checkpoint",
                deltas=deltas,
                txids=[f"TX{idx}"],
                status="settled",
                memo=memo,
            )
        )

    tamper_balance = p.bool()
    ledger_balances = {
        XRPL_TOKEN_MAP[res][0]: running[res] + (1 if tamper_balance and res == "food" else 0)
        for res in sorted(XRPL_RESOURCES)
    }
    has_pending = p.bool()
    pending = (
        [
            SettlementRecord(
                day=99,
                location="PendingTown",
                deltas={"food": -1},
                txids=[],
                status="pending",
                memo=f"TRAIL|RUN:{run_id}|DAY:99",
            )
        ]
        if has_pending
        else []
    )

    report = reconcile(
        run_id=run_id,
        seed=seed,
        minted_initial=minted,
        ledger_balances=ledger_balances,
        last_settled_supplies=running,
        settlements=settlements,
        pending=pending,
        player_address="rPlayer",
        issuer_address="rIssuer",
    )

    expected_memo_ok = not (tamper_memo and n_settlements > 0)
    expected_pass = (not tamper_balance) and (not has_pending) and expected_memo_ok
    assert report.memo_ok is expected_memo_ok
    assert report.passed is expected_pass


def TestOneInput(data: bytes) -> None:  # noqa: N802
    """libFuzzer / Atheris dispatcher across all five Escape the Valley targets."""
    if not data:
        return
    selector = data[0] % 5
    payload = data[1:]
    if selector == 0:
        check_camp_command_parser(payload)
    elif selector == 1:
        with tempfile.TemporaryDirectory() as tmp:
            check_save_and_secrets_loader(payload, Path(tmp))
    elif selector == 2:
        with tempfile.TemporaryDirectory() as tmp:
            check_event_loader(payload, Path(tmp))
    elif selector == 3:
        check_step_engine_invariants(payload)
    else:
        check_ledger_reconcile(payload)


if __name__ == "__main__":
    raise SystemExit(main(TestOneInput))
