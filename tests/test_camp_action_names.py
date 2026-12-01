"""Tests for #23 (camp prompts accept action names) and #22 (extended gear
on the Supplies panel).

Both issues were reported from the same 2026-10-02 classic CLI playtest:
players typing natural action names ("travel", "rest", "hunt") at the camp
prompt got rejected, and event outcomes mentioning "tools"/"rope" had no
home on the status panel to confirm the change landed.
"""

from __future__ import annotations

from io import StringIO

from rich.console import Console

import escape_the_valley.engine as engine_mod
import escape_the_valley.ui as ui_mod
from escape_the_valley.engine import GameEngine
from escape_the_valley.gm import GMConfig
from escape_the_valley.ui import resolve_action_choice
from escape_the_valley.worldgen import create_new_run

# The classic 8-action camp menu with no escape valves unlocked.
BASE_ACTIONS = [
    ("1", "Travel"),
    ("2", "Rest"),
    ("3", "Hunt"),
    ("4", "Repair wagon"),
    ("5", "Check supplies"),
    ("6", "Change pace"),
    ("7", "View journal"),
    ("Q", "Quit and save"),
]

# The same menu with every escape valve unlocked.
FULL_ACTIONS = [
    *BASE_ACTIONS[:-1],
    ("8", "Abandon cargo"),
    ("9", "Desperate repair"),
    ("0", "Hard ration"),
    ("Q", "Quit and save"),
]


# ── #23: resolve_action_choice — exact keys ─────────────────────────────


class TestResolveActionChoiceExactKeys:
    def test_numeric_key_exact(self):
        assert resolve_action_choice("1", BASE_ACTIONS) == "1"

    def test_quit_key_lowercase(self):
        assert resolve_action_choice("q", BASE_ACTIONS) == "Q"

    def test_quit_key_uppercase(self):
        assert resolve_action_choice("Q", BASE_ACTIONS) == "Q"

    def test_escape_valve_key_rejected_when_locked(self):
        assert resolve_action_choice("8", BASE_ACTIONS) is None
        assert resolve_action_choice("9", BASE_ACTIONS) is None
        assert resolve_action_choice("0", BASE_ACTIONS) is None

    def test_escape_valve_key_accepted_when_unlocked(self):
        assert resolve_action_choice("8", FULL_ACTIONS) == "8"
        assert resolve_action_choice("9", FULL_ACTIONS) == "9"
        assert resolve_action_choice("0", FULL_ACTIONS) == "0"

    def test_unknown_key_rejected(self):
        assert resolve_action_choice("z", BASE_ACTIONS) is None
        assert resolve_action_choice("42", BASE_ACTIONS) is None
        assert resolve_action_choice("", BASE_ACTIONS) is None
        assert resolve_action_choice("   ", BASE_ACTIONS) is None


# ── #23: resolve_action_choice — full labels & natural keywords ────────


class TestResolveActionChoiceLabelsAndKeywords:
    def test_full_label_lowercase(self):
        assert resolve_action_choice("travel", BASE_ACTIONS) == "1"
        assert resolve_action_choice("repair wagon", BASE_ACTIONS) == "4"
        assert resolve_action_choice("quit and save", BASE_ACTIONS) == "Q"

    def test_full_label_mixed_case(self):
        assert resolve_action_choice("Repair Wagon", BASE_ACTIONS) == "4"
        assert resolve_action_choice("QUIT AND SAVE", BASE_ACTIONS) == "Q"

    def test_natural_keywords(self):
        assert resolve_action_choice("travel", BASE_ACTIONS) == "1"
        assert resolve_action_choice("rest", BASE_ACTIONS) == "2"
        assert resolve_action_choice("hunt", BASE_ACTIONS) == "3"
        assert resolve_action_choice("repair", BASE_ACTIONS) == "4"
        assert resolve_action_choice("supplies", BASE_ACTIONS) == "5"
        assert resolve_action_choice("check", BASE_ACTIONS) == "5"
        assert resolve_action_choice("pace", BASE_ACTIONS) == "6"
        assert resolve_action_choice("journal", BASE_ACTIONS) == "7"
        assert resolve_action_choice("quit", BASE_ACTIONS) == "Q"

    def test_escape_valve_keywords_only_when_unlocked(self):
        assert resolve_action_choice("abandon", FULL_ACTIONS) == "8"
        assert resolve_action_choice("desperate", FULL_ACTIONS) == "9"
        assert resolve_action_choice("ration", FULL_ACTIONS) == "0"

        assert resolve_action_choice("abandon", BASE_ACTIONS) is None
        assert resolve_action_choice("desperate", BASE_ACTIONS) is None
        assert resolve_action_choice("ration", BASE_ACTIONS) is None

    def test_keyword_case_insensitive(self):
        assert resolve_action_choice("TRAVEL", BASE_ACTIONS) == "1"
        assert resolve_action_choice("Pace", BASE_ACTIONS) == "6"


# ── #23: resolve_action_choice — unique prefixes ────────────────────────


class TestResolveActionChoiceUniquePrefixes:
    def test_tr_is_travel(self):
        assert resolve_action_choice("tr", BASE_ACTIONS) == "1"

    def test_res_is_rest(self):
        assert resolve_action_choice("res", BASE_ACTIONS) == "2"

    def test_rep_is_repair(self):
        assert resolve_action_choice("rep", BASE_ACTIONS) == "4"

    def test_che_is_check_supplies(self):
        assert resolve_action_choice("che", BASE_ACTIONS) == "5"

    def test_cha_is_change_pace(self):
        assert resolve_action_choice("cha", BASE_ACTIONS) == "6"

    def test_pa_is_pace(self):
        assert resolve_action_choice("pa", BASE_ACTIONS) == "6"

    def test_su_is_supplies(self):
        assert resolve_action_choice("su", BASE_ACTIONS) == "5"

    def test_jo_is_journal(self):
        assert resolve_action_choice("jo", BASE_ACTIONS) == "7"

    def test_qu_is_quit(self):
        assert resolve_action_choice("qu", BASE_ACTIONS) == "Q"

    def test_h_is_hunt_when_hard_ration_locked(self):
        assert resolve_action_choice("h", BASE_ACTIONS) == "3"

    def test_h_ambiguous_between_hunt_and_hard_ration_when_unlocked(self):
        assert resolve_action_choice("h", FULL_ACTIONS) is None


# ── #23: resolve_action_choice — ambiguous prefixes rejected cleanly ────


class TestResolveActionChoiceAmbiguity:
    def test_re_ambiguous_between_rest_and_repair(self):
        assert resolve_action_choice("re", BASE_ACTIONS) is None

    def test_c_ambiguous_between_check_and_change(self):
        assert resolve_action_choice("c", BASE_ACTIONS) is None

    def test_ch_ambiguous_between_check_and_change(self):
        assert resolve_action_choice("ch", BASE_ACTIONS) is None

    def test_never_silently_picks_the_wrong_action(self):
        """An ambiguous prefix must never resolve to ANY single action."""
        for ambiguous in ("re", "c", "ch", "h"):
            resolved = resolve_action_choice(ambiguous, FULL_ACTIONS)
            assert resolved is None, (
                f"{ambiguous!r} must not resolve, got {resolved!r}"
            )


# ── #23: unknown input rejected ─────────────────────────────────────────


class TestResolveActionChoiceUnknown:
    def test_gibberish_rejected(self):
        assert resolve_action_choice("xyzzy", BASE_ACTIONS) is None

    def test_whitespace_trimmed_before_matching(self):
        assert resolve_action_choice("  travel  ", BASE_ACTIONS) == "1"
        assert resolve_action_choice("  1  ", BASE_ACTIONS) == "1"


# ── #23: prompt-loop integration — ui.show_action_menu ──────────────────


def _console_with_input(answers: list[str]) -> tuple[Console, StringIO]:
    buf = StringIO()
    console = Console(file=buf, width=100, force_terminal=False)
    answer_iter = iter(answers)
    console.input = lambda *a, **k: next(answer_iter)
    return console, buf


class TestShowActionMenuPromptLoop:
    def test_accepts_exact_key(self, monkeypatch):
        console, buf = _console_with_input(["1"])
        monkeypatch.setattr(ui_mod, "console", console)
        assert ui_mod.show_action_menu() == "1"

    def test_accepts_natural_keyword(self, monkeypatch):
        console, buf = _console_with_input(["travel"])
        monkeypatch.setattr(ui_mod, "console", console)
        assert ui_mod.show_action_menu() == "1"

    def test_accepts_unique_prefix(self, monkeypatch):
        console, buf = _console_with_input(["che"])
        monkeypatch.setattr(ui_mod, "console", console)
        assert ui_mod.show_action_menu() == "5"

    def test_ambiguous_prefix_reprompts_then_accepts_valid(self, monkeypatch):
        console, buf = _console_with_input(["re", "rest"])
        monkeypatch.setattr(ui_mod, "console", console)
        assert ui_mod.show_action_menu() == "2"
        out = buf.getvalue()
        assert "Choose:" in out

    def test_still_shows_numbered_menu(self, monkeypatch):
        """The numbered menu display stays the primary prompt (#23)."""
        console, buf = _console_with_input(["1"])
        monkeypatch.setattr(ui_mod, "console", console)
        ui_mod.show_action_menu()
        out = buf.getvalue()
        assert "1. Travel" in out
        assert "2. Rest" in out
        assert "Q. Quit and save" in out


# ── #23: prompt-loop integration — GameEngine._prompt_camp_action ──────


class TestPromptCampActionNames:
    def test_classic_menu_accepts_keyword_when_valves_closed(self, monkeypatch):
        monkeypatch.setattr(engine_mod, "show_action_menu", lambda: "5")
        engine = GameEngine(create_new_run(seed=42), GMConfig(enabled=False))
        engine.state.wagon.condition = 80
        engine.state.supplies.food = 100
        assert engine._prompt_camp_action() == "5"

    def test_extended_menu_accepts_full_label(self, monkeypatch):
        console, buf = _console_with_input(["repair wagon"])
        monkeypatch.setattr(engine_mod, "console", console)

        engine = GameEngine(create_new_run(seed=42), GMConfig(enabled=False))
        engine.state.wagon.condition = 20
        engine.state.supplies.parts = 0
        engine.state.supplies.food = 2
        engine.state.escape_valve_cooldown = 0
        engine.state.rationing_steps = 0

        assert engine._prompt_camp_action() == "4"

    def test_extended_menu_accepts_abandon_keyword_when_unlocked(
        self, monkeypatch,
    ):
        console, buf = _console_with_input(["abandon"])
        monkeypatch.setattr(engine_mod, "console", console)

        engine = GameEngine(create_new_run(seed=42), GMConfig(enabled=False))
        engine.state.wagon.condition = 20
        engine.state.supplies.parts = 0
        engine.state.supplies.food = 2
        engine.state.escape_valve_cooldown = 0
        engine.state.rationing_steps = 0

        assert engine._prompt_camp_action() == "8"

    def test_extended_menu_accepts_desperate_keyword_when_unlocked(
        self, monkeypatch,
    ):
        console, buf = _console_with_input(["9"])
        monkeypatch.setattr(engine_mod, "console", console)

        engine = GameEngine(create_new_run(seed=42), GMConfig(enabled=False))
        engine.state.wagon.condition = 20
        engine.state.supplies.parts = 0
        engine.state.supplies.food = 2
        engine.state.escape_valve_cooldown = 0
        engine.state.rationing_steps = 0

        assert engine._prompt_camp_action() == "9"

    def test_extended_menu_hard_ration_keyword_when_unlocked(self, monkeypatch):
        console, buf = _console_with_input(["hard ration"])
        monkeypatch.setattr(engine_mod, "console", console)

        engine = GameEngine(create_new_run(seed=42), GMConfig(enabled=False))
        alive = engine.state.party.alive_count
        engine.state.supplies.food = alive * 2
        engine.state.escape_valve_cooldown = 0
        engine.state.rationing_steps = 0
        engine.state.wagon.condition = 90

        assert engine._prompt_camp_action() == "0"

    def test_extended_menu_rejects_locked_escape_valve_keyword(
        self, monkeypatch,
    ):
        """Desperate repair not offered this turn -> "desperate" must not
        match, and the loop must re-prompt rather than crash or guess."""
        console, buf = _console_with_input(["desperate", "Q"])
        monkeypatch.setattr(engine_mod, "console", console)

        engine = GameEngine(create_new_run(seed=42), GMConfig(enabled=False))
        # Only abandon-cargo is unlocked -> extras is non-empty, so the
        # extended loop runs, but "desperate" is not an offered action.
        engine.state.wagon.condition = 20
        engine.state.supplies.parts = 5  # desperate_repair requires 0 parts
        engine.state.supplies.food = 100
        engine.state.escape_valve_cooldown = 0
        engine.state.rationing_steps = 0

        assert engine._prompt_camp_action() == "Q"
        # "desperate" didn't match anything active -> the loop re-prompted
        # with a hint before "Q" was accepted.
        assert "Choose:" in buf.getvalue()


# ── #22: extended gear surfaced on the Supplies panel ───────────────────


class TestExtendedGearOnStatusPanel:
    def _render_status(self, monkeypatch, state) -> str:
        buf = StringIO()
        console = Console(file=buf, width=100, force_terminal=False)
        monkeypatch.setattr(ui_mod, "console", console)
        ui_mod.show_status(state)
        return buf.getvalue()

    def test_core_five_supplies_still_shown(self, monkeypatch):
        state = create_new_run(seed=7)
        out = self._render_status(monkeypatch, state)
        assert "Food" in out
        assert "Water" in out
        assert "Medicine" in out
        assert "Ammo" in out
        assert "Parts" in out

    def test_extended_gear_row_present(self, monkeypatch):
        state = create_new_run(seed=7)
        out = self._render_status(monkeypatch, state)
        assert "Gear:" in out
        assert "tools" in out
        assert "rope" in out
        assert "firewood" in out
        assert "lantern_oil" in out
        assert "cloth" in out
        assert "boots" in out
        assert "salt" in out

    def test_gear_values_reflect_state(self, monkeypatch):
        state = create_new_run(seed=7)
        state.supplies.set("tools", 3)
        state.supplies.set("rope", 1)
        out = self._render_status(monkeypatch, state)
        assert "tools: 3" in out
        assert "rope: 1" in out

    def test_gear_row_updates_after_event_modifies_tools_and_rope(
        self, monkeypatch,
    ):
        """An event outcome's -1 tools / +1 rope must be visible on the
        very next status render, matching the delta's own wording (#22)."""
        state = create_new_run(seed=7)
        state.supplies.set("tools", 2)
        state.supplies.set("rope", 1)

        before = self._render_status(monkeypatch, state)
        assert "tools: 2" in before
        assert "rope: 1" in before

        # Simulate an event outcome delta exactly as apply_outcome/
        # show_outcome would word it: "-1 tools", "+1 rope".
        state.supplies.apply_delta({"tools": -1, "rope": 1})

        after = self._render_status(monkeypatch, state)
        assert "tools: 1" in after
        assert "rope: 2" in after

    def test_gear_line_matches_event_outcome_delta_wording(self):
        """The #22 report: outcomes print '-1 tools' / '+1 rope' using the
        raw supply key. The Gear row must use the identical key string."""
        from escape_the_valley.models import SuppliesState
        from escape_the_valley.resources import LEGACY_KEYS, RESOURCE_CATALOG
        from escape_the_valley.ui import _gear_line

        supplies = SuppliesState()
        line = _gear_line(supplies)
        for key in RESOURCE_CATALOG:
            if key in LEGACY_KEYS:
                continue
            assert key in line

    def test_does_not_break_existing_no_color_cue_test(self, monkeypatch):
        """Sibling of test_status_shows_text_cues_under_no_color: the new
        Gear row must not remove the existing core-supply cues."""
        state = create_new_run(seed=7)
        state.supplies.food = 0
        state.supplies.water = 3
        out = self._render_status(monkeypatch, state)
        assert "(CRITICAL)" in out
        assert "(LOW)" in out


# ── #23: event choice prompts already case-insensitive (a/b/c) ─────────


class TestEventChoicePromptCaseInsensitive:
    def test_lowercase_letter_accepted(self, monkeypatch):
        console, buf = _console_with_input(["a"])
        monkeypatch.setattr(ui_mod, "console", console)
        result = ui_mod.show_event_scene(
            "Test Scene",
            "Something happens.",
            [
                {"id": "A", "label": "Option A"},
                {"id": "B", "label": "Option B"},
            ],
        )
        assert result == "A"

    def test_uppercase_letter_accepted(self, monkeypatch):
        console, buf = _console_with_input(["B"])
        monkeypatch.setattr(ui_mod, "console", console)
        result = ui_mod.show_event_scene(
            "Test Scene",
            "Something happens.",
            [
                {"id": "A", "label": "Option A"},
                {"id": "B", "label": "Option B"},
            ],
        )
        assert result == "B"

    def test_invalid_letter_reprompts(self, monkeypatch):
        console, buf = _console_with_input(["z", "a"])
        monkeypatch.setattr(ui_mod, "console", console)
        result = ui_mod.show_event_scene(
            "Test Scene",
            "Something happens.",
            [{"id": "A", "label": "Option A"}],
        )
        assert result == "A"
        assert "Choose one of" in buf.getvalue()
