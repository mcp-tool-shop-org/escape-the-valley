"""Tests for event system."""

import logging

from escape_the_valley.event_loader import load_json_events
from escape_the_valley.events import (
    EventCategory,
    advertised_inventory_cost,
    apply_outcome,
    build_event_library,
    can_spend_uncanny_token,
    resolve_event,
    select_event,
)
from escape_the_valley.models import GMProfile, SeededRNG
from escape_the_valley.worldgen import create_new_run


class TestEventLibrary:
    def test_has_events(self):
        lib = build_event_library()
        assert len(lib) >= 25

    def test_has_all_categories(self):
        lib = build_event_library()
        categories = {e.category for e in lib}
        assert EventCategory.SURVIVAL in categories
        assert EventCategory.HUMAN in categories
        assert EventCategory.FOLKLORE in categories
        assert EventCategory.BIG in categories

    def test_all_have_fallbacks(self):
        lib = build_event_library()
        for event in lib:
            assert event.fallback_narration, f"{event.event_id} missing fallback narration"
            assert event.fallback_choices or event.outcome_templates, (
                f"{event.event_id} missing fallback choices"
            )


class TestEventSelection:
    def test_deterministic(self):
        lib = build_event_library()
        state1 = create_new_run(seed=42)
        state2 = create_new_run(seed=42)
        rng1 = SeededRNG(42)
        rng2 = SeededRNG(42)
        e1 = select_event(state1, rng1, lib)
        e2 = select_event(state2, rng2, lib)
        assert e1.event_id == e2.event_id

    def test_profile_affects_selection(self):
        """Different profiles should produce different event distributions over many draws."""
        lib = build_event_library()

        # Run many selections with each profile
        results: dict[str, dict[str, int]] = {}
        for profile in [GMProfile.CHRONICLER, GMProfile.LANTERN]:
            state = create_new_run(seed=42, gm_profile=profile)
            rng = SeededRNG(100)
            counts: dict[str, int] = {}
            for _ in range(100):
                event = select_event(state, rng, lib)
                cat = event.category.value
                counts[cat] = counts.get(cat, 0) + 1
            results[profile.value] = counts

        # Lantern should have more folklore than Chronicler
        chron_folklore = results.get("chronicler", {}).get("folklore", 0)
        lantern_folklore = results.get("lantern", {}).get("folklore", 0)
        assert lantern_folklore >= chron_folklore


class TestUncannyTokens:
    def test_chronicler_restrictive(self):
        state = create_new_run(seed=42, gm_profile=GMProfile.CHRONICLER)
        lib = build_event_library()
        uncanny_events = [e for e in lib if e.costs_uncanny_token]
        low_sev = [e for e in uncanny_events if e.severity == "low"]

        # Chronicler should not spend tokens on low-severity uncanny
        for event in low_sev:
            assert not can_spend_uncanny_token(state, event)

    def test_no_tokens_blocks(self):
        state = create_new_run(seed=42, gm_profile=GMProfile.LANTERN)
        state.uncanny_tokens = 0
        lib = build_event_library()
        uncanny_events = [e for e in lib if e.costs_uncanny_token]
        for event in uncanny_events:
            assert not can_spend_uncanny_token(state, event)

    def test_weirdness_gate_blocks_below_level_2(self):
        """ENG-A-02 / D2: no uncanny-token spend below weirdness_level 2,
        even on the most permissive profile with tokens in hand."""
        lib = build_event_library()
        uncanny_events = [e for e in lib if e.costs_uncanny_token]
        assert uncanny_events  # sanity — there are token-costing events

        for level in (0, 1):
            state = create_new_run(seed=42, gm_profile=GMProfile.LANTERN)
            state.weirdness_level = level
            state.uncanny_tokens = 2  # tokens ARE available
            for event in uncanny_events:
                assert not can_spend_uncanny_token(state, event), (
                    f"{event.event_id} spent a token at weirdness {level}"
                )

    def test_weirdness_gate_allows_at_level_2_per_profile(self):
        """At weirdness_level >= 2 the existing profile rules govern again:
        Lantern can spend on a tagged uncanny event; Chronicler cannot spend
        on a low-severity one."""
        lib = build_event_library()
        uncanny_events = [e for e in lib if e.costs_uncanny_token]
        tagged = [e for e in uncanny_events if "folklore:uncanny" in e.tags]
        assert tagged

        lantern = create_new_run(seed=42, gm_profile=GMProfile.LANTERN)
        lantern.weirdness_level = 2
        lantern.uncanny_tokens = 2
        # Lantern allows any folklore:uncanny event once gated open.
        assert can_spend_uncanny_token(lantern, tagged[0])

        # Chronicler still refuses low-severity uncanny even at level 2.
        chron = create_new_run(seed=42, gm_profile=GMProfile.CHRONICLER)
        chron.weirdness_level = 2
        chron.uncanny_tokens = 2
        low_sev = [e for e in uncanny_events if e.severity == "low"]
        for event in low_sev:
            assert not can_spend_uncanny_token(chron, event)

    # ── F-001af851 / F-5f77f476 regression: JSON-loaded uncanny events must
    # behave like the 5 hand-authored ones (reachable + actually spend a
    # token), not silently fall back to unreachable-for-Chronicler / free. ──

    def test_json_band3_events_carry_uncanny_tag(self):
        """F-001af851: every JSON-loaded band>=3 event must carry the literal
        'folklore:uncanny' tag that can_spend_uncanny_token() checks, matching
        the FolkloreType.UNCANNY the loader already set on the typed field.
        Before the fix, the loader populated the enum but never the tag, so
        the profile-gating check in events.py never matched any JSON event."""
        json_events = load_json_events()
        band3 = [e for e in json_events if e.costs_uncanny_token]
        assert band3, "sanity: the data file must still have band>=3 content"
        for e in band3:
            assert "folklore:uncanny" in e.tags, (
                f"{e.event_id}: costs_uncanny_token but missing the "
                "'folklore:uncanny' tag can_spend_uncanny_token() checks"
            )

    def test_json_uncanny_event_reachable_by_chronicler(self):
        """F-001af851: Chronicler's reachability check is
        `severity in (medium, high) and 'folklore:uncanny' in tags`. Before
        the fix this was always False for JSON content (no JSON event ever
        carried the literal tag), so Chronicler could NEVER select any of the
        15 band>=3 JSON events, under any state."""
        json_events = load_json_events()
        band3 = [e for e in json_events if e.costs_uncanny_token]

        state = create_new_run(seed=42, gm_profile=GMProfile.CHRONICLER)
        state.weirdness_level = 2
        state.uncanny_tokens = 2
        reachable = [e for e in band3 if can_spend_uncanny_token(state, e)]
        assert reachable, "no JSON-loaded uncanny event is reachable by Chronicler"

    def test_json_uncanny_event_spends_token_on_resolve(self):
        """F-5f77f476: resolving a choice on a JSON-loaded band>=3 event
        through the real resolve_event() must decrement state.uncanny_tokens
        by exactly 1 — the absence of this test is what let 15 of ~20
        uncanny-gated events resolve for free."""
        json_events = load_json_events()
        band3 = [e for e in json_events if e.costs_uncanny_token]
        assert band3
        event = band3[0]
        choice_id = next(iter(event.outcome_templates))

        state = create_new_run(seed=42, gm_profile=GMProfile.LANTERN)
        state.uncanny_tokens = 2
        rng = SeededRNG(1)

        resolve_event(state, event, choice_id, rng)

        assert state.uncanny_tokens == 1

    def test_all_json_band3_outcomes_flagged_to_spend(self):
        """Every choice (not just the first) on every band>=3 JSON event must
        carry the spend flag — _convert_profile() runs once per choice, so a
        partial fix could flag choice A but miss B/C/D."""
        json_events = load_json_events()
        band3 = [e for e in json_events if e.costs_uncanny_token]
        assert band3
        for e in band3:
            for cid, outcome in e.outcome_templates.items():
                assert "uncanny_token_spent" in outcome.special_flags, (
                    f"{e.event_id} choice {cid} does not spend an uncanny token"
                )


class TestVarietyGuards:
    def test_cooldown_reduces_repeats(self):
        """Tag cooldown should reduce consecutive same-family events."""
        lib = build_event_library()
        state = create_new_run(seed=42)
        rng = SeededRNG(99)

        # Draw 50 events and track primary tag families
        families = []
        for _ in range(50):
            event = select_event(state, rng, lib)
            primary = event.tags[0] if event.tags else event.category.value
            families.append(primary)

        # Count consecutive same-family pairs
        consecutive = sum(
            1 for i in range(1, len(families)) if families[i] == families[i - 1]
        )
        # With cooldown, consecutive repeats should be < 30% of draws
        assert consecutive < len(families) * 0.3, (
            f"Too many consecutive repeats: {consecutive}/{len(families)}"
        )

    def test_cooldown_buffer_grows(self):
        """Selecting events should populate recent_event_tags."""
        lib = build_event_library()
        state = create_new_run(seed=42)
        rng = SeededRNG(42)
        assert len(state.recent_event_tags) == 0
        select_event(state, rng, lib)
        assert len(state.recent_event_tags) == 1

    def test_twist_boosts_river_events(self):
        """FLOOD_YEAR twist should increase river event frequency."""
        from escape_the_valley.models import TwistModifier
        lib = build_event_library()

        # Without twist
        state_no = create_new_run(seed=42)
        rng_no = SeededRNG(100)
        river_no = sum(
            1 for _ in range(200)
            if "river" in select_event(state_no, rng_no, lib).tags
        )

        # With flood year twist
        state_flood = create_new_run(seed=42)
        state_flood.twists = [TwistModifier.FLOOD_YEAR]
        rng_flood = SeededRNG(100)
        river_flood = sum(
            1 for _ in range(200)
            if "river" in select_event(state_flood, rng_flood, lib).tags
        )

        assert river_flood >= river_no


class TestWeatherFilter:
    """ENG-A-06: weather-gated events are excluded when the current weather
    doesn't match and included when it does."""

    def _weather_lib(self):
        from escape_the_valley.events import EventOutcome, EventSkeleton
        from escape_the_valley.models import Weather

        storm_only = EventSkeleton(
            event_id="storm_gated",
            title="Storm Only",
            category=EventCategory.SURVIVAL,
            tags=["weather"],
            base_weight=1.0,
            weather_filter=[Weather.STORM],
            fallback_narration="x",
            outcome_templates={"A": EventOutcome()},
        )
        always = EventSkeleton(
            event_id="always",
            title="Always",
            category=EventCategory.SURVIVAL,
            tags=["survival"],
            base_weight=1.0,
            fallback_narration="x",
            outcome_templates={"A": EventOutcome()},
        )
        return [storm_only, always], storm_only, always

    def test_excluded_when_weather_mismatch(self):
        from escape_the_valley.models import Weather

        lib, storm_only, _ = self._weather_lib()
        state = create_new_run(seed=42)
        # Draw many times in CLEAR weather — the storm-gated event must never win.
        for i in range(50):
            rng = SeededRNG(i)
            chosen = select_event(state, rng, lib, weather=Weather.CLEAR)
            assert chosen.event_id != "storm_gated"

    def test_included_when_weather_matches(self):
        from escape_the_valley.models import Weather

        lib, _, _ = self._weather_lib()
        state = create_new_run(seed=42)
        ids = set()
        for i in range(50):
            rng = SeededRNG(i)
            ids.add(select_event(state, rng, lib, weather=Weather.STORM).event_id)
        # In STORM weather the gated event is eligible and should appear.
        assert "storm_gated" in ids

    def test_none_weather_skips_filter(self):
        """Back-compat: callers that pass no weather keep weather-gated events
        eligible (the pre-fix behavior, but now explicit)."""
        from escape_the_valley.models import Weather

        lib, _, _ = self._weather_lib()
        state = create_new_run(seed=42)
        ids = set()
        for i in range(50):
            rng = SeededRNG(i)
            ids.add(select_event(state, rng, lib).event_id)  # weather=None
        assert "storm_gated" in ids
        # And confirm the symmetric case really does gate when weather is set.
        clear_ids = {
            select_event(state, SeededRNG(i), lib, weather=Weather.CLEAR).event_id
            for i in range(50)
        }
        assert "storm_gated" not in clear_ids


class TestSeverityCurve:
    def test_severity_shifts_late_game(self):
        """Late-game state should produce more high-severity events."""
        lib = build_event_library()
        high_sev = [e for e in lib if e.severity == "high"]
        assert high_sev, "event library must contain at least one high-severity event"

        # Early game (progress ~0)
        state_early = create_new_run(seed=42)
        state_early.distance_traveled = 0
        state_early.total_distance = 200
        rng_early = SeededRNG(100)
        early_high = sum(
            1 for _ in range(500)
            if select_event(state_early, rng_early, lib).severity == "high"
        )

        # Late game (progress ~0.9)
        state_late = create_new_run(seed=42)
        state_late.distance_traveled = 180
        state_late.total_distance = 200
        rng_late = SeededRNG(100)
        late_high = sum(
            1 for _ in range(500)
            if select_event(state_late, rng_late, lib).severity == "high"
        )

        assert late_high >= early_high


class TestEventResolution:
    def test_resolve_produces_outcome(self):
        state = create_new_run(seed=42)
        lib = build_event_library()
        rng = SeededRNG(42)
        event = lib[0]  # first event
        assert event.fallback_choices, "first event must define fallback_choices"
        choice_id = event.fallback_choices[0].choice_id
        outcome = resolve_event(state, event, choice_id, rng)
        assert outcome is not None


class TestUndefinedChoiceMiss:
    """F-fa99f19f: step_engine.py letters a GM scene's choices positionally
    (A..D, up to 4) independent of how many entries an event's own
    outcome_templates defines. Measured against the live library, 153/260
    events have exactly 2 outcome_templates and 107/260 have 3 -- none has a
    4th -- so a 3- or 4-choice GM scene routinely hands resolve_event() a
    letter ("C" or "D") the underlying event never defined. Pre-fix,
    resolve_event() answered that with a blank EventOutcome() indistinguishable
    from a legitimate zero-delta outcome: the player picks a labelled,
    on-screen option and nothing detectably happens. These tests pin the
    fix: a real, non-blank, logged outcome instead of silence.
    """

    def _lettered_event(self):
        from escape_the_valley.events import EventOutcome, EventSkeleton

        # Mirrors the real shape: two defined outcomes (the majority case in
        # the live library, per the 153/260 measurement above), so "C"/"D"
        # are exactly the kind of GM-offered-but-undefined letters at issue.
        return EventSkeleton(
            event_id="test_two_choice_event",
            title="Test",
            category=EventCategory.SURVIVAL,
            fallback_narration="x",
            outcome_templates={
                "A": EventOutcome(supplies_delta={"food": -1}),
                "B": EventOutcome(time_cost=1),
            },
        )

    def test_offered_letter_beyond_templates_is_not_a_silent_noop(self):
        """A scene offering more choices than the event has outcomes must not
        produce a selectable option that silently does nothing. Fails
        pre-fix: resolve_event() returned EventOutcome() (all-zero, no
        special_flags), identical to a legitimate zero-delta outcome."""
        from escape_the_valley.events import EventOutcome

        state = create_new_run(seed=42)
        event = self._lettered_event()
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "C", rng)

        assert outcome != EventOutcome(), (
            "an offered-but-undefined choice must not resolve to a blank, "
            "indistinguishable-from-legitimate no-op outcome"
        )
        assert "undefined_choice_miss" in outcome.special_flags

    def test_fourth_letter_beyond_templates_is_also_a_visible_miss(self):
        """Same as above for the 4-choice-scene case ("D") -- the brief's
        measurement found 0/260 events define a 4th outcome at all, so any
        4-choice GM scene hits this on every single event in the library."""
        from escape_the_valley.events import EventOutcome

        state = create_new_run(seed=42)
        event = self._lettered_event()
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "D", rng)

        assert outcome != EventOutcome()
        assert "undefined_choice_miss" in outcome.special_flags

    def test_visible_miss_does_not_draw_rng(self):
        """The miss path must stay a pure, deterministic fallback -- drawing
        RNG here would shift the seeded draw sequence for every resolve()
        call that follows in the same run, silently breaking replay.
        SeededRNG.counter increments once per draw (models.py), so an
        unchanged counter is a direct proof of zero draws."""
        state = create_new_run(seed=42)
        event = self._lettered_event()
        rng = SeededRNG(42)

        before = rng.counter
        resolve_event(state, event, "Z", rng)

        assert rng.counter == before

    def test_missing_template_choice_logs_a_warning(self, caplog):
        """Matches event_loader.py's established diagnostic style (F-fa99f19f
        fix): a WARNING naming both the event_id and the offending choice_id,
        where previously events.py logged nothing at all."""
        state = create_new_run(seed=42)
        event = self._lettered_event()
        rng = SeededRNG(42)

        with caplog.at_level(logging.WARNING):
            resolve_event(state, event, "D", rng)

        matches = [r for r in caplog.records if "test_two_choice_event" in r.message]
        assert matches, "expected a warning naming the event_id"
        assert any("'D'" in r.message or '"D"' in r.message for r in matches)

    def test_known_choice_ids_are_unaffected(self):
        """Guard against over-fixing: a choice_id that IS in outcome_templates
        must still resolve to that template's real deltas, not the miss."""
        state = create_new_run(seed=42)
        event = self._lettered_event()
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "B", rng)

        assert outcome.time_cost == 1
        assert "undefined_choice_miss" not in outcome.special_flags


class TestAnimalsHealthOutcome:
    """ENG-A-03: animals_health deltas affect the wagon team, not party health."""

    def test_apply_outcome_changes_wagon_animals_not_party(self):
        from escape_the_valley.events import EventOutcome, apply_outcome

        state = create_new_run(seed=42)
        state.wagon.animals_health = 80
        party_health_before = [m.health for m in state.party.members]

        apply_outcome(state, EventOutcome(animals_health_delta=-25))

        assert state.wagon.animals_health == 55
        # Party member health is untouched.
        assert [m.health for m in state.party.members] == party_health_before

    def test_animals_health_clamped(self):
        from escape_the_valley.events import EventOutcome, apply_outcome

        state = create_new_run(seed=42)
        state.wagon.animals_health = 10
        apply_outcome(state, EventOutcome(animals_health_delta=-50))
        assert state.wagon.animals_health == 0  # clamped low

        state.wagon.animals_health = 90
        apply_outcome(state, EventOutcome(animals_health_delta=50))
        assert state.wagon.animals_health == 100  # clamped high

    def test_resolve_carries_animals_health_from_template(self):
        from escape_the_valley.events import (
            EventOutcome,
            EventSkeleton,
            resolve_event,
        )

        state = create_new_run(seed=42)
        event = EventSkeleton(
            event_id="test_animals",
            title="Test",
            category=EventCategory.SURVIVAL,
            outcome_templates={"A": EventOutcome(animals_health_delta=-12)},
        )
        rng = SeededRNG(42)
        outcome = resolve_event(state, event, "A", rng)
        assert outcome.animals_health_delta == -12


def _hand_event(event_id: str):
    lib = build_event_library()
    return next(e for e in lib if e.event_id == event_id)


class TestAdvertisedInventoryCosts:
    """F-54ac123d: hand-authored choices that advertise rope/parts/food/tools
    must gate or debit. An empty pack must not receive the 'used the item'
    success; a stocked pack must actually spend the consumable.
    """

    def test_quicksand_rope_debits_when_present(self):
        state = create_new_run(seed=42)
        state.supplies.set("rope", 2)
        morale_before = state.party.morale
        event = _hand_event("quicksand")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert outcome.supplies_delta.get("rope") == -1
        assert "insufficient_supplies" not in outcome.special_flags
        assert state.supplies.get("rope") == 1
        assert state.party.morale == morale_before + 2

    def test_quicksand_rope_zero_is_not_the_safe_outcome(self):
        state = create_new_run(seed=42)
        state.supplies.set("rope", 0)
        morale_before = state.party.morale
        health_before = [m.health for m in state.party.members]
        event = _hand_event("quicksand")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert state.supplies.get("rope") == 0
        assert "insufficient_supplies" in outcome.special_flags
        assert outcome.morale_delta <= -2
        assert state.party.morale == morale_before + outcome.morale_delta
        # Advertised-safe rescue without rope is not safe.
        assert outcome.health_delta < 0
        assert [m.health for m in state.party.members] != health_before

    def test_flash_flood_rope_debits_when_present(self):
        state = create_new_run(seed=42)
        state.supplies.set("rope", 2)
        event = _hand_event("flash_flood")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert outcome.supplies_delta.get("rope") == -1
        assert "insufficient_supplies" not in outcome.special_flags
        assert state.supplies.get("rope") == 1
        assert outcome.time_cost == 1

    def test_flash_flood_rope_zero_is_not_safe(self):
        state = create_new_run(seed=42)
        state.supplies.set("rope", 0)
        event = _hand_event("flash_flood")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert state.supplies.get("rope") == 0
        assert "insufficient_supplies" in outcome.special_flags
        assert outcome.health_delta < 0 or outcome.wagon_delta < 0

    def test_broken_axle_parts_zero_does_not_repair(self):
        state = create_new_run(seed=42)
        state.supplies.set("parts", 0)
        state.wagon.condition = 50
        event = _hand_event("broken_axle")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert state.supplies.get("parts") == 0
        assert state.wagon.condition == 50  # no free +10
        assert "insufficient_supplies" in outcome.special_flags
        assert outcome.wagon_delta <= 0

    def test_broken_axle_parts_present_repairs_and_debits(self):
        state = create_new_run(seed=42)
        state.supplies.set("parts", 3)
        state.wagon.condition = 50
        event = _hand_event("broken_axle")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert outcome.supplies_delta.get("parts") == -1
        assert "insufficient_supplies" not in outcome.special_flags
        assert state.supplies.get("parts") == 2
        assert state.wagon.condition == 60

    def test_toll_bridge_food_zero_is_not_free_passage(self):
        state = create_new_run(seed=42)
        state.supplies.set("food", 0)
        remaining_before = state.distance_remaining
        event = _hand_event("toll_bridge")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert state.supplies.get("food") == 0
        assert "insufficient_supplies" in outcome.special_flags
        assert outcome.time_cost >= 1
        assert outcome.distance_delta >= 5
        assert state.distance_remaining == remaining_before + outcome.distance_delta

    def test_toll_bridge_food_pays(self):
        state = create_new_run(seed=42)
        state.supplies.set("food", 10)
        remaining_before = state.distance_remaining
        event = _hand_event("toll_bridge")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert outcome.supplies_delta.get("food") == -5
        assert "insufficient_supplies" not in outcome.special_flags
        assert state.supplies.get("food") == 5
        assert state.distance_remaining == remaining_before  # paid passage, no detour

    def test_broken_wheel_tools_zero_is_not_partial_fix(self):
        state = create_new_run(seed=42)
        state.supplies.set("tools", 0)
        state.wagon.condition = 50
        event = _hand_event("broken_wheel")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "B", rng)
        apply_outcome(state, outcome)

        assert state.supplies.get("tools") == 0
        assert "insufficient_supplies" in outcome.special_flags
        # With tools the partial fix is wagon-5; without tools it is worse.
        assert outcome.wagon_delta < -5
        assert state.wagon.condition < 45

    def test_broken_wheel_tools_present_partial_fix_does_not_consume_tools(self):
        state = create_new_run(seed=42)
        state.supplies.set("tools", 1)
        state.wagon.condition = 50
        event = _hand_event("broken_wheel")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "B", rng)
        apply_outcome(state, outcome)

        assert "insufficient_supplies" not in outcome.special_flags
        assert outcome.wagon_delta == -5
        assert state.wagon.condition == 45
        assert state.supplies.get("tools") == 1  # durable: gate, don't debit

    def test_unaffordable_path_does_not_draw_rng(self):
        state = create_new_run(seed=42)
        state.supplies.set("rope", 0)
        event = _hand_event("quicksand")
        rng = SeededRNG(42)

        before = rng.counter
        resolve_event(state, event, "A", rng)
        assert rng.counter == before

    def test_consequence_food_loss_is_not_gated(self):
        """Storm wait still resolves when food is 0 — that delta is a
        consequence, not an advertised payment. F-54ac123d must not start
        treating every negative supplies_delta as a gate."""
        state = create_new_run(seed=42)
        state.supplies.set("food", 0)
        state.supplies.set("water", 0)
        event = _hand_event("storm_sudden")
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert "insufficient_supplies" not in outcome.special_flags
        assert outcome.time_cost == 1
        assert outcome.morale_delta == -3

    def test_empty_hints_do_not_invent_a_json_style_gate(self):
        """Wave 34: do not invent preconditions for JSON skeletons (empty
        cost_hint/risk_hint). A synthetic choice with a food debit but no
        advertised copy still applies its other deltas when food is 0."""
        from escape_the_valley.events import ChoiceTemplate, EventOutcome, EventSkeleton

        state = create_new_run(seed=42)
        state.supplies.set("food", 0)
        state.wagon.condition = 50
        event = EventSkeleton(
            event_id="json_shaped",
            title="Test",
            category=EventCategory.SURVIVAL,
            fallback_choices=[
                ChoiceTemplate("A", "Push on.", "TRAVEL", "BOLD", "", ""),
            ],
            outcome_templates={
                "A": EventOutcome(supplies_delta={"food": -5}, wagon_delta=-4),
            },
        )
        rng = SeededRNG(42)

        outcome = resolve_event(state, event, "A", rng)
        apply_outcome(state, outcome)

        assert "insufficient_supplies" not in outcome.special_flags
        assert state.wagon.condition == 46
        assert state.supplies.get("food") == 0

    def test_library_quicksand_and_flood_templates_debit_rope(self):
        qs = _hand_event("quicksand")
        ff = _hand_event("flash_flood")
        assert qs.outcome_templates["A"].supplies_delta.get("rope") == -1
        assert ff.outcome_templates["A"].supplies_delta.get("rope") == -1

    def test_advertised_cost_parser_reads_cost_and_risk_hints(self):
        qs = _hand_event("quicksand")
        choice_a = next(c for c in qs.fallback_choices if c.choice_id == "A")
        costs = advertised_inventory_cost(choice_a, qs.outcome_templates["A"])
        assert costs.get("rope") == 1

        wheel = _hand_event("broken_wheel")
        choice_b = next(c for c in wheel.fallback_choices if c.choice_id == "B")
        costs_b = advertised_inventory_cost(choice_b, wheel.outcome_templates["B"])
        assert costs_b.get("tools") == 1
        assert "parts" not in costs_b


class TestIssue20And21Fixes:
    """#20 and #21 behaviour tests (must fail on 1.3.1 base commit de19ff8)."""

    # Exact 1.3.1 (de19ff8) event sequence on seed 42, GM off, repeated Travel
    # choosing 'A' at every event and route fork:
    # (travel_step, day, event_id, rng_counter_after_select_event)
    SEED_42_EVENTS_1_3_1 = [
        (1, 1, "f1_017", 206),
        (6, 2, "f1_020", 238),
        (8, 3, "f4_066", 252),
        (9, 3, "f5_110", 260),
        (12, 4, "f1_006", 281),
        (14, 5, "f5_118", 295),
        (17, 6, "f1_036", 310),
        (18, 6, "f5_090", 319),
        (20, 7, "f4_058", 334),
        (21, 7, "f2_010", 343),
        (22, 8, "animal_lame", 352),
        (24, 9, "f1_028", 367),
        (29, 10, "f5_115", 401),
        (30, 10, "whispering_tree", 409),
        (31, 11, "f4_045", 416),
        (32, 11, "f3_028", 425),
        (33, 12, "storm_sudden", 432),
        (35, 12, "f3_032", 444),
        (36, 13, "f3_040", 450),
        # At Travel 37 (Day 13, Event 20), 1.3.1 repeats 'f3_028' ('Itinerant
        # Blacksmith'), which already fired 4 event steps earlier at Travel 32:
        (37, 13, "f3_028", 456),
        (38, 14, "f2_015", 461),
    ]

    # Exact 1.3.2 event sequence on seed 42, GM off, repeated Travel ('A'):
    # Matches 1.3.1 identically through Event 19 (Travel 36, Day 13, rng 450)
    # and diverges at Event 20 (Travel 37, Day 13) where the 'f3_028' repeat
    # is rejected by the N=4 event-id cooldown and re-drawn as 'f5_114'.
    SEED_42_EVENTS_1_3_2 = [
        (1, 1, "f1_017", 206),
        (6, 2, "f1_020", 238),
        (8, 3, "f4_066", 252),
        (9, 3, "f5_110", 260),
        (12, 4, "f1_006", 281),
        (14, 5, "f5_118", 295),
        (17, 6, "f1_036", 310),
        (18, 6, "f5_090", 319),
        (20, 7, "f4_058", 334),
        (21, 7, "f2_010", 343),
        (22, 8, "animal_lame", 352),
        (24, 9, "f1_028", 367),
        (29, 10, "f5_115", 401),
        (30, 10, "whispering_tree", 409),
        (31, 11, "f4_045", 416),
        (32, 11, "f3_028", 425),
        (33, 12, "storm_sudden", 432),
        (35, 12, "f3_032", 444),
        (36, 13, "f3_040", 450),
        (37, 13, "f5_114", 457),
        (39, 14, "f5_099", 467),
    ]

    def test_gm_off_outcome_panel_renders_summary_once(self, monkeypatch):
        """#20: GM-off Outcome panel must not print the fallback summary twice."""
        from io import StringIO

        from rich.console import Console

        import escape_the_valley.engine as engine_mod
        import escape_the_valley.ui as ui_mod
        from escape_the_valley.engine import GameEngine
        from escape_the_valley.gm import GMConfig

        buf = StringIO()
        test_console = Console(file=buf, width=100, force_terminal=False)
        monkeypatch.setattr(ui_mod, "console", test_console)
        monkeypatch.setattr(engine_mod, "show_event_scene", lambda *a, **k: "A")

        state = create_new_run(seed=42)
        eng = GameEngine(state, GMConfig(enabled=False))
        monkeypatch.setattr(engine_mod, "save_game", lambda *a, **k: None)

        eng._do_travel()

        rendered = buf.getvalue()
        summary = "wagon -2, morale -2, 1 time lost"
        assert rendered.count(summary) == 1, (
            f"Expected fallback outcome summary once in Outcome panel, "
            f"got {rendered.count(summary)} times:\n{rendered}"
        )
        assert state.journal[-1].outcome == summary

        # Direct call guard if narration and callout ever match:
        buf2 = StringIO()
        monkeypatch.setattr(
            ui_mod, "console", Console(file=buf2, width=100, force_terminal=False)
        )
        ui_mod.show_outcome("Outcome", summary, summary, {})
        assert buf2.getvalue().count(summary) == 1

    def test_seed_42_gm_off_repeated_travel_never_repeats_within_cooldown(self):
        """#21: repeated Travel (seed 42, GM off; and seed 20) never fires the
        same event_id on consecutive event steps or within N=4 event steps."""
        from escape_the_valley.gm import GMConfig
        from escape_the_valley.intent import GamePhase, IntentAction, PlayerIntent
        from escape_the_valley.step_engine import StepEngine

        for seed in (42, 20):
            state = create_new_run(seed=seed)
            eng = StepEngine(state, GMConfig(enabled=False))
            event_ids: list[str] = []
            while eng.phase != GamePhase.GAME_OVER:
                if eng.phase == GamePhase.CAMP:
                    eng.step(PlayerIntent(IntentAction.TRAVEL))
                elif eng.phase == GamePhase.EVENT:
                    assert eng._pending_event is not None
                    event_ids.append(eng._pending_event.event_id)
                    eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))
                elif eng.phase == GamePhase.ROUTE:
                    eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))

            assert len(event_ids) >= 15
            # No consecutive duplicate event_id:
            for i in range(1, len(event_ids)):
                assert event_ids[i] != event_ids[i - 1], (
                    f"seed {seed}: consecutive event_id repeat {event_ids[i]!r} "
                    f"at event index {i - 1} -> {i}"
                )
            # And no repeat within the N=4 event cooldown window:
            window = 4
            for i in range(len(event_ids)):
                recent = event_ids[max(0, i - window):i]
                assert event_ids[i] not in recent, (
                    f"seed {seed}: event_id {event_ids[i]!r} at index {i} "
                    f"repeated within cooldown window {window} (recent={recent})"
                )

    def test_seed_42_gm_off_event_sequence_pin_131_vs_132(self):
        """#21 Publisher pinning condition: seed 42 (GM off, repeated Travel)
        matches 1.3.1's event sequence up to Travel 36 (Event 19, Day 13) and
        differs at Travel 37 (Event 20, Day 13) where 1.3.1 repeated f3_028."""
        from escape_the_valley.gm import GMConfig
        from escape_the_valley.intent import GamePhase, IntentAction, PlayerIntent
        from escape_the_valley.step_engine import StepEngine

        # Verify recorded 1.3.1 vs 1.3.2 tables match up to index 19 and differ at 19:
        assert self.SEED_42_EVENTS_1_3_1[:19] == self.SEED_42_EVENTS_1_3_2[:19]
        assert self.SEED_42_EVENTS_1_3_1[19] == (37, 13, "f3_028", 456)
        assert self.SEED_42_EVENTS_1_3_2[19] == (37, 13, "f5_114", 457)
        assert self.SEED_42_EVENTS_1_3_1[19] != self.SEED_42_EVENTS_1_3_2[19]

        state = create_new_run(seed=42)
        eng = StepEngine(state, GMConfig(enabled=False))
        travel_step = 0
        observed: list[tuple[int, int, str, int]] = []
        while eng.phase != GamePhase.GAME_OVER:
            if eng.phase == GamePhase.CAMP:
                travel_step += 1
                eng.step(PlayerIntent(IntentAction.TRAVEL))
            elif eng.phase == GamePhase.EVENT:
                assert eng._pending_event is not None
                observed.append(
                    (
                        travel_step,
                        state.day,
                        eng._pending_event.event_id,
                        eng.rng.counter,
                    )
                )
                eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))
            elif eng.phase == GamePhase.ROUTE:
                eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))

        assert observed[:19] == self.SEED_42_EVENTS_1_3_1[:19]
        assert observed == self.SEED_42_EVENTS_1_3_2

    def test_save_and_reload_mid_cooldown_suppresses_same_repeat(
        self, tmp_path, monkeypatch
    ):
        """Preservation test: PR #40 fix-up 1 (#21): saving and reloading
        mid-cooldown (after Travel 35 on seed 42, while f3_028 from Travel 32
        is inside the N=4 cooldown window) rebuilds the cooldown history from
        state.journal and suppresses the f3_028 repeat at Travel 37 identically
        to an uninterrupted run."""
        import escape_the_valley.step_engine as step_engine_mod
        from escape_the_valley.events import _recent_event_id_history
        from escape_the_valley.gm import GMConfig
        from escape_the_valley.intent import GamePhase, IntentAction, PlayerIntent
        from escape_the_valley.save import load_game, save_game
        from escape_the_valley.step_engine import StepEngine

        monkeypatch.setattr(
            step_engine_mod,
            "save_game",
            lambda st, base_dir=None: save_game(st, tmp_path),
        )

        state = create_new_run(seed=42)
        eng = StepEngine(state, GMConfig(enabled=False))
        travel_step = 0
        observed: list[tuple[int, int, str, int]] = []

        while eng.phase != GamePhase.GAME_OVER:
            if eng.phase == GamePhase.CAMP:
                if travel_step == 35:
                    break
                travel_step += 1
                eng.step(PlayerIntent(IntentAction.TRAVEL))
            elif eng.phase == GamePhase.EVENT:
                assert eng._pending_event is not None
                observed.append(
                    (
                        travel_step,
                        eng.state.day,
                        eng._pending_event.event_id,
                        eng.rng.counter,
                    )
                )
                eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))
            elif eng.phase == GamePhase.ROUTE:
                eng.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))

        assert eng.phase == GamePhase.CAMP
        assert eng.state.distance_remaining > 0
        assert _recent_event_id_history(eng.state) == [
            "f4_045",
            "f3_028",
            "storm_sudden",
            "f3_032",
        ]

        # Reload from disk into a brand-new StepEngine mid-cooldown:
        loaded = load_game(tmp_path)
        assert loaded is not None
        assert getattr(loaded, "_recent_event_ids", None) is None
        assert _recent_event_id_history(loaded) == [
            "f4_045",
            "f3_028",
            "storm_sudden",
            "f3_032",
        ]

        eng2 = StepEngine(loaded, GMConfig(enabled=False))
        while eng2.phase != GamePhase.GAME_OVER:
            if eng2.phase == GamePhase.CAMP:
                travel_step += 1
                eng2.step(PlayerIntent(IntentAction.TRAVEL))
            elif eng2.phase == GamePhase.EVENT:
                assert eng2._pending_event is not None
                observed.append(
                    (
                        travel_step,
                        eng2.state.day,
                        eng2._pending_event.event_id,
                        eng2.rng.counter,
                    )
                )
                eng2.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))
            elif eng2.phase == GamePhase.ROUTE:
                eng2.step(PlayerIntent(IntentAction.CHOOSE, choice_id="A"))

        assert observed[19] == (37, 13, "f5_114", 457)
        assert observed == self.SEED_42_EVENTS_1_3_2


    def test_show_event_strips_trailing_periods_from_choice_hints(self, monkeypatch):
        """#21: trailing periods on risk_hint and cost_hint are stripped before
        joining so '(... .; ...)' and '... .)' never appear."""
        from io import StringIO

        from rich.console import Console

        import escape_the_valley.ui as ui_mod

        buf = StringIO()
        test_console = Console(file=buf, width=100, force_terminal=False)
        monkeypatch.setattr(test_console, "input", lambda *a, **k: "A")
        monkeypatch.setattr(ui_mod, "console", test_console)
        ui_mod.show_event_scene(
            "Lame Animal",
            "One of the draft animals is favoring its left foreleg badly.",
            [
                {
                    "id": "A",
                    "label": "Rest the animal for a day.",
                    "risk_hint": "Time cost, animal recovers.",
                    "cost_hint": "A day.",
                }
            ],
        )
        out = buf.getvalue()
        assert ".;" not in out
        assert ".)" not in out
        assert "(Time cost, animal recovers; A day)" in out

    def test_distance_remaining_singular_one_mile_both_engines(self, monkeypatch):
        """#21: distance_remaining == 1 uses singular '1 mile remaining.' in
        both StepEngine and GameEngine."""
        from io import StringIO

        from rich.console import Console

        import escape_the_valley.engine as engine_mod
        import escape_the_valley.ui as ui_mod
        from escape_the_valley.engine import GameEngine
        from escape_the_valley.gm import GMConfig
        from escape_the_valley.intent import IntentAction, PlayerIntent
        from escape_the_valley.step_engine import StepEngine

        # 1. StepEngine:
        state_step = create_new_run(seed=42)
        eng_step = StepEngine(state_step, GMConfig(enabled=False))
        # Seed 42 starts with steady pace (5 miles/turn); set distance_remaining=6
        # so one travel step leaves distance_remaining == 1.
        state_step.distance_remaining = 6
        eng_step.step(PlayerIntent(IntentAction.TRAVEL))
        assert state_step.distance_remaining == 1
        joined_lines = "\n".join(eng_step.msgs.lines)
        assert "1 mile remaining." in joined_lines
        assert "1 miles" not in joined_lines

        # 2. GameEngine:
        buf = StringIO()
        monkeypatch.setattr(
            ui_mod, "console", Console(file=buf, width=100, force_terminal=False)
        )
        monkeypatch.setattr(engine_mod, "show_event_scene", lambda *a, **k: "A")
        monkeypatch.setattr(engine_mod, "save_game", lambda *a, **k: None)

        state_cli = create_new_run(seed=42)
        state_cli.distance_remaining = 6
        eng_cli = GameEngine(state_cli, GMConfig(enabled=False))
        eng_cli._do_travel()
        cli_out = buf.getvalue()
        assert "1 mile remaining." in cli_out
        assert "1 miles" not in cli_out


