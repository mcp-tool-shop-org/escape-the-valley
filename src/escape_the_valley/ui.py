"""Terminal UX — Rich panels, menus, journal display."""

from __future__ import annotations

import os
import sys

from rich import box
from rich.console import Console, Group
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .models import Condition, JournalEntry, Pace, RunState
from .resources import LEGACY_KEYS, RESOURCE_CATALOG


def _ensure_utf8_stdio() -> None:
    """Reconfigure stdout/stderr to UTF-8 with replacement on non-UTF-8 pipes (#19)."""
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _no_color() -> bool:
    """Honor the NO_COLOR convention (https://no-color.org).

    cli-tui-B-06: when NO_COLOR is set (to anything), the player has asked for
    a monochrome terminal. We still need urgency to survive, which is why the
    danger cues below are plain text, not just color.
    """
    return os.environ.get("NO_COLOR") is not None


# Issue #27: _ensure_utf8_stdio() must NOT run at import time -- importing
# this module as a library (e.g. from a test, or from another tool) must
# never mutate the process's sys.stdout/sys.stderr. It is called only from
# the CLI entrypoint (cli.main_callback) once a real CLI invocation starts.
#
# Rich already auto-detects NO_COLOR, but we pin it explicitly so the
# behavior is deterministic and testable regardless of Rich version.
console = Console(no_color=_no_color())


def _supply_cue(val: int, warning_low: int | None = None) -> str:
    """Non-color urgency tag for a supply count (cli-tui-B-06 / F-c0b4e383).

    Returns a plain-text tag so a critically low resource is legible on a
    monochrome or colorblind read, where a red number alone is invisible.

    Thresholds come from ``ResourceDef.warning_low`` (0 is always CRITICAL).
    The one-arg form keeps the historical band of 5 so older call sites and
    tests stay stable; paint paths must pass the catalog value.
    """
    if val <= 0:
        return " (CRITICAL)"
    threshold = 5 if warning_low is None else warning_low
    if threshold > 0 and val <= threshold:
        return " (LOW)"
    return ""


def _health_cue(health: int, *, alive: bool = True) -> str:
    """Plain (!) marker for the CLI/TUI health band (cli-tui-B-06)."""
    if alive and health <= 30:
        return " (!)"
    return ""


def _wagon_cue(condition: int) -> str:
    """Plain wagon-condition tag, keyed off the same 15/30 bands as warnings."""
    if condition <= 15:
        return " (CRITICAL)"
    if condition < 30:
        return " (LOW)"
    return ""


def _morale_cue(morale: int) -> str:
    """Plain morale tag, same 20/40 bands as show_status (F-9f5f308e)."""
    if morale <= 20:
        return " (CRITICAL)"
    if morale <= 40:
        return " (LOW)"
    return ""


def show_title_screen() -> None:
    """Display the game title."""
    title = Text()
    title.append("ESCAPE THE VALLEY", style="bold")
    title.append("\n")
    title.append("Ledger Trail", style="dim")
    console.print(Panel(title, border_style="dim", box=box.DOUBLE))
    console.print()


def _wrap_gear_line(text: str, max_width: int) -> str:
    """Wrap comma-separated gear entries cleanly without splitting 'key: val'."""
    if max_width <= 0 or len(text) <= max_width or not text.startswith("Gear: "):
        return text
    items = text[len("Gear: "):].split(", ")
    lines: list[str] = []
    cur = "Gear:"
    for idx, item in enumerate(items):
        sep = " " if cur == "Gear:" else ", "
        candidate = f"{cur}{sep}{item}"
        reserve = 1 if idx < len(items) - 1 else 0
        if len(candidate) + reserve <= max_width or cur == "Gear:":
            cur = candidate
        else:
            lines.append(f"{cur},")
            cur = item
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def _gear_line(supplies) -> str:
    """One-line extended-gear readout for the Supplies panel (#22).

    The five core supplies (food/water/meds/ammo/parts) get their own rows
    above; every OTHER entry in RESOURCE_CATALOG (firewood, salt, rope,
    tools, lantern_oil, cloth, boots) only ever showed up when an event
    outcome printed a delta like "-1 tools" — the status panel never
    listed them, so players had no way to see current tools/rope/etc or
    confirm the delta actually landed. Keys are reported verbatim (e.g.
    "tools", "lantern_oil") so they read identically to the delta text in
    show_outcome's "+1 rope" / "-1 tools" callouts.
    """
    parts = []
    for key, rdef in RESOURCE_CATALOG.items():
        if key in LEGACY_KEYS:
            continue
        val = supplies.get(key)
        cue = _supply_cue(val, rdef.warning_low)
        parts.append(f"{key}{cue}: {val}")
    return "Gear: " + ", ".join(parts)


def show_status(state: RunState) -> None:
    """Show the main camp status panel."""
    node = _find_node(state)
    location_name = node.name if node else "Unknown"
    biome = node.biome.value if node else "?"

    # Status header
    header = Table(
        show_header=False,
        box=None,
        padding=(0, 1),
        pad_edge=False,
        expand=True,
    )
    if console.width < 72:
        header.add_column()
        header.add_column()
        header.add_row(
            f"Day {state.day}  |  {state.time_of_day.value.title()}",
            f"Pace: {state.wagon.pace.value}",
        )
        header.add_row(
            f"Location: {escape(location_name)}",
            f"Biome: {escape(biome)}",
        )
        header.add_row(
            f"Distance to next: {state.distance_remaining} mi",
            f"Traveled: {state.distance_traveled} mi",
        )
    else:
        header.add_column()
        header.add_column()
        header.add_column()
        header.add_row(
            f"Day {state.day}  |  {state.time_of_day.value.title()}",
            f"Location: {escape(location_name)}",
            f"Biome: {escape(biome)}",
        )
        header.add_row(
            f"Pace: {state.wagon.pace.value}",
            f"Distance to next: {state.distance_remaining} mi",
            f"Traveled: {state.distance_traveled} mi",
        )
    console.print(Panel(
        header, title="[bold]Trail Status[/bold]",
        border_style="blue", box=box.ROUNDED,
    ))

    # Party
    party_table = Table(
        show_header=True,
        box=box.SIMPLE,
        header_style="bold",
        expand=True,
    )
    party_table.add_column("Name", no_wrap=True)
    party_table.add_column("Health", no_wrap=True)
    party_table.add_column("Condition", no_wrap=True)
    party_table.add_column("Traits")

    for member in state.party.members:
        health_style = "green" if member.health > 60 else "yellow" if member.health > 30 else "red"
        if not member.is_alive():
            health_style = "dim red"

        cond_style = "green" if member.condition == Condition.HEALTHY else "yellow"
        if not member.is_alive():
            cond_style = "dim"

        # cli-tui-B-06: critically low health gets a plain (!) marker so the
        # danger survives a monochrome read, not just a red number.
        health_cue = _health_cue(member.health, alive=member.is_alive())
        if member.is_alive():
            health_cell = f"[{health_style}]{member.health}{health_cue}[/]"
        else:
            health_cell = "[dim]dead[/]"

        safe_name = escape(member.name)
        party_table.add_row(
            safe_name if member.is_alive() else f"[dim strikethrough]{safe_name}[/]",
            health_cell,
            f"[{cond_style}]{member.condition.value}[/]" if member.is_alive() else "",
            ", ".join(t.value for t in member.traits) if member.is_alive() else "",
        )

    # cli-tui-B-06: a plain morale tag so low/critical morale reads without
    # relying on the panel border color alone.
    morale = state.party.morale
    morale_cue = _morale_cue(morale)
    console.print(Panel(
        party_table,
        title=f"[bold]Party[/bold]  Morale: {morale}/100{morale_cue}",
        border_style=(
            "green" if morale > 40
            else "yellow" if morale > 20
            else "red"
        ),
        box=box.ROUNDED,
    ))

    # Supplies + Wagon side by side
    # F-c0b4e383: put the (LOW)/(CRITICAL) tag on the *name* column so a
    # width-80 force_terminal capture cannot wrap '0 (CRITICAL)' in the
    # 8-wide value cell to '(CRITI…'. Cue thresholds come from the catalog
    # (meds/parts warning_low=1), not a global 5.
    supplies_table = Table(
        show_header=False,
        box=None,
        padding=(0, 1),
        pad_edge=False,
        expand=True,
    )
    supplies_table.add_column(no_wrap=True)
    supplies_table.add_column(justify="right", no_wrap=True)

    s = state.supplies
    for name, key in (
        ("Food", "food"),
        ("Water", "water"),
        ("Medicine", "meds"),
        ("Ammo", "ammo"),
        ("Parts", "parts"),
    ):
        val = s.get(key)
        warning_low = RESOURCE_CATALOG[key].warning_low
        cue = _supply_cue(val, warning_low)
        if val <= 0:
            style = "red bold"
        elif warning_low > 0 and val <= warning_low:
            style = "yellow"
        else:
            style = ""
        val_cell = f"[{style}]{val}[/]" if style else str(val)
        supplies_table.add_row(f"{name}{cue}", val_cell)

    wagon_cue = _wagon_cue(state.wagon.condition)
    wagon_text = (
        f"Condition: {_bar(state.wagon.condition, width=14)}{wagon_cue}\n"
        f"Animals:   {_bar(state.wagon.animals_health, width=14)}"
    )

    # #22: a compact "Gear: ..." row under the five core supplies so an
    # event outcome's "-1 tools" / "+1 rope" has somewhere to be seen and
    # confirmed, instead of only ever flashing by in the outcome callout.
    wagon_col_w = 45
    stacked = console.width < 78
    supplies_inner_w = (
        max(1, console.width - 4)
        if stacked
        else max(1, console.width - wagon_col_w - 6)
    )
    gear_text = _wrap_gear_line(_gear_line(s), supplies_inner_w)
    supplies_content = Group(supplies_table, Text(gear_text, style="dim"))

    supplies_panel = Panel(
        supplies_content, title="[bold]Supplies[/bold]",
        box=box.ROUNDED, border_style="cyan",
    )
    wagon_panel = Panel(
        wagon_text, title="[bold]Wagon[/bold]",
        box=box.ROUNDED, border_style="cyan",
    )
    if stacked:
        console.print(supplies_panel)
        console.print(wagon_panel)
    else:
        cols = Table(
            show_header=False,
            box=None,
            padding=(0, 1),
            pad_edge=False,
            expand=True,
        )
        cols.add_column(ratio=1)
        cols.add_column(width=wagon_col_w)
        cols.add_row(supplies_panel, wagon_panel)
        console.print(cols)


def show_event_scene(title: str, narration: str, choices: list[dict]) -> str:
    """Display an event scene and get player choice."""
    console.print()
    console.print(Panel(
        Text(narration or ""),
        title=f"[bold yellow]{escape(title or '')}[/bold yellow]",
        border_style="yellow",
        box=box.DOUBLE,
    ))

    for i, choice in enumerate(choices):
        choice_id = str(choice.get("id") or chr(65 + i))
        label = str(choice.get("label") or f"Option {choice_id}")
        risk = str(choice.get("risk_hint") or "").rstrip(".")
        cost = str(choice.get("cost_hint") or "").rstrip(".")

        hint = ""
        if risk or cost:
            parts = []
            if risk:
                parts.append(escape(risk))
            if cost:
                parts.append(escape(cost))
            hint = f" [dim]({'; '.join(parts)})[/dim]"

        console.print(f"  [bold]{escape(choice_id)}[/bold]. {escape(label)}{hint}")

    console.print()

    valid_ids = [str(c.get("id") or chr(65 + i)) for i, c in enumerate(choices)]
    while True:
        answer = console.input("[bold]Your choice: [/bold]").strip().upper()
        if answer in valid_ids:
            return answer
        console.print(
            f"  [dim]Choose one of: {', '.join(escape(vid) for vid in valid_ids)}[/dim]"
        )


def _is_numeric_delta(val: object) -> bool:
    """True for a delta value safe to do arithmetic on (cli-tui-008 guard).

    A corrupted/loaded save (an older schema, partial corruption, or a future
    engine change) can carry a non-numeric delta value. Shared by
    show_outcome and _delta_magnitude so both degrade the same way — skip the
    bad value — instead of raising.
    """
    return isinstance(val, (int, float))


def _delta_magnitude(deltas: dict) -> float:
    """Magnitude of a journal entry's deltas, ignoring non-numeric values.

    Sibling guard to cli-tui-008 (show_outcome): show_game_over ranks journal
    entries by ``abs(sum(deltas.values()))`` to find the "most notable event".
    The same non-numeric delta that show_outcome already defends against
    would raise an uncaught TypeError here too — at the worst possible
    moment, since this only runs once a run has ended and the player is about
    to see the summary screen (F-5ed15e0b).
    """
    if not deltas:
        return 0
    return abs(sum(v for v in deltas.values() if _is_numeric_delta(v)))


def show_outcome(title: str, narration: str, callout: str, deltas: dict) -> None:
    """Display the outcome of a choice."""
    text = escape(narration or "")
    if callout and callout != narration:
        text += f"\n\n[bold]{escape(callout)}[/bold]"

    if deltas:
        delta_parts = []
        for key, val in deltas.items():
            # Guard against a corrupted/loaded save with a non-numeric delta —
            # skip it rather than raise a raw TypeError to the player
            # (cli-tui-008).
            if not _is_numeric_delta(val):
                continue
            safe_key = escape(str(key))
            if val > 0:
                delta_parts.append(f"[green]+{val} {safe_key}[/green]")
            elif val < 0:
                delta_parts.append(f"[red]{val} {safe_key}[/red]")
        if delta_parts:
            text += f"\n\n{' | '.join(delta_parts)}"

    console.print(Panel(
        text,
        title=f"[bold]{escape(title or '')}[/bold]",
        border_style="dim",
        box=box.ROUNDED,
    ))


# ── Camp action resolution (#23) ──────────────────────────────────────

# Natural keywords a player might type for an action instead of its menu
# key or exact label. Most are redundant with the label's own first word
# (which a plain prefix check already covers for free, e.g. "check
# supplies" already matches "che") -- they are still listed explicitly so
# this table stays the single, auditable source of truth for every word
# this module treats as meaning that action. Keywords that name a LATER
# word in the label ("supplies", "pace", "ration") are the ones that
# actually need to be here, since a label-prefix check alone cannot reach
# them.
_ACTION_ALIASES: dict[str, tuple[str, ...]] = {
    "Travel": ("travel",),
    "Rest": ("rest",),
    "Hunt": ("hunt",),
    "Repair wagon": ("repair",),
    "Check supplies": ("check", "supplies"),
    "Change pace": ("pace",),
    "View journal": ("journal",),
    "Quit and save": ("quit",),
    "Abandon cargo": ("abandon",),
    "Desperate repair": ("desperate",),
    "Hard ration": ("ration",),
}


def resolve_action_choice(
    raw: str, actions: list[tuple[str, str]],
) -> str | None:
    """Resolve free-form camp input against the active action menu (#23).

    ``actions`` is the exact (key, label) list currently on offer -- the
    numbered menu stays the primary, displayed prompt; this just widens
    what counts as a valid answer to it so "travel", "Repair wagon", and
    unique abbreviations like "tr" or "che" all work alongside "1".

    Accepted, in priority order:
      1. The exact menu key, case-insensitive ("q" -> "Q"). Keys are
         unique by construction, so this can never be ambiguous.
      2. The exact full label, or a known natural keyword for it,
         case-insensitive ("travel", "repair wagon", "pace", "ration").
      3. Any case-insensitive prefix that is unique across every label
         and keyword of every *active* action ("tr" -> "1", "che" -> "5").

    Returns ``None`` -- never a guess -- when the input matches nothing,
    or matches two or more active actions ambiguously ("re" matches both
    "rest" and "repair wagon"; "c" matches both "check supplies" and
    "change pace"). The caller is expected to re-prompt.
    """
    text = raw.strip().lower()
    if not text:
        return None

    # 1. Exact key match.
    for key, _label in actions:
        if text == key.lower():
            return key

    words_by_key: dict[str, set[str]] = {}
    for key, label in actions:
        words = {label.lower()}
        words.update(_ACTION_ALIASES.get(label, ()))
        words_by_key[key] = words

    # 2. Exact label/keyword match.
    exact = {key for key, words in words_by_key.items() if text in words}
    if len(exact) == 1:
        return next(iter(exact))
    if len(exact) > 1:
        return None

    # 3. Unique prefix match across every label/keyword word.
    prefixed = {
        key for key, words in words_by_key.items()
        if any(word.startswith(text) for word in words)
    }
    if len(prefixed) == 1:
        return next(iter(prefixed))
    return None


def show_action_menu() -> str:
    """Show the main action menu and get choice."""
    console.print()
    actions = [
        ("1", "Travel"),
        ("2", "Rest"),
        ("3", "Hunt"),
        ("4", "Repair wagon"),
        ("5", "Check supplies"),
        ("6", "Change pace"),
        ("7", "View journal"),
        ("Q", "Quit and save"),
    ]

    for key, label in actions:
        console.print(f"  [bold]{key}[/bold]. {label}")

    console.print()
    valid_keys = sorted(a[0] for a in actions)
    while True:
        try:
            raw = console.input("[bold]What do you do? [/bold]").strip()
        except EOFError:
            return "Q"
        resolved = resolve_action_choice(raw, actions)
        if resolved is not None:
            return resolved
        console.print(f"  [dim]Choose: {', '.join(valid_keys)}[/dim]")


def show_pace_menu(current: Pace) -> Pace:
    """Show pace selection menu."""
    console.print(f"\n  Current pace: [bold]{current.value}[/bold]")
    paces = [
        ("1", Pace.SLOW, "Slow — less consumption, less distance, fewer breakdowns"),
        ("2", Pace.STEADY, "Steady — balanced"),
        ("3", Pace.HARD, "Hard — more distance, more consumption, more breakdowns"),
    ]
    for key, pace, desc in paces:
        marker = " [bold green]<[/bold green]" if pace == current else ""
        console.print(f"  [bold]{key}[/bold]. {desc}{marker}")

    while True:
        try:
            answer = console.input("\n[bold]Set pace: [/bold]").strip()
        except EOFError:
            return current
        for key, pace, _ in paces:
            if answer == key:
                return pace
        console.print("  [dim]Choose 1, 2, or 3[/dim]")


def show_journal(entries: list[JournalEntry], limit: int = 10) -> None:
    """Display recent journal entries."""
    if not entries:
        console.print("  [dim]No journal entries yet.[/dim]")
        return

    recent = entries[-limit:]
    for entry in recent:
        console.print(f"\n  [bold]Day {entry.day}[/bold] — {escape(entry.location)}")
        console.print(f"  [yellow]{escape(entry.scene_title)}[/yellow]")
        if entry.narration:
            snip = entry.narration[:200] + ("..." if len(entry.narration) > 200 else "")
            console.print(f"  {escape(snip)}")
        if entry.choice_made:
            console.print(f"  [dim]Choice: {escape(entry.choice_made)}[/dim]")
        if entry.outcome:
            snip = entry.outcome[:200] + ("..." if len(entry.outcome) > 200 else "")
            console.print(f"  {escape(snip)}")
    console.print()


def show_game_over(state: RunState) -> None:
    """Display end-of-run summary."""
    console.print()
    if state.victory:
        title_text = "[bold green]YOU ESCAPED THE VALLEY[/bold green]"
    else:
        title_text = "[bold red]THE TRAIL CLAIMS ANOTHER[/bold red]"

    summary = f"Days traveled: {state.day}\n"
    summary += f"Distance covered: {state.distance_traveled} miles\n"
    summary += f"Survivors: {state.party.alive_count}/{len(state.party.members)}\n"

    if state.ending and state.ending.headline:
        summary += f"\n{state.ending.headline}\n"
    elif state.cause_of_death and not state.victory:
        summary += f"\n{state.cause_of_death}\n"

    if state.ending:
        from .gm import build_deterministic_epilogue
        epi = build_deterministic_epilogue(state, state.ending).strip()
        headline = (state.ending.headline or "").strip()
        if headline and epi.startswith(headline):
            epi = epi[len(headline):].lstrip()
        if epi:
            # Short closer — first two sentences, same idea as TUI EndScreen.
            parts = [p.strip() for p in epi.replace("!", ".").split(".") if p.strip()]
            short = ". ".join(parts[:2])
            if short and not short.endswith("."):
                short += "."
            summary += f"\n{short}\n"

    fallen = [m for m in state.party.members if not m.is_alive()]
    if fallen:
        summary += "\nThe fallen:\n"
        for member in fallen:
            cause = member.death_cause or "unknown"
            summary += f"  {member.name} ({cause})\n"

    summary += f"\nSeed: {state.seed}  |  Run ID: {state.run_id}"
    summary += f"\nProfile: {state.gm_profile.value}"

    if state.journal:
        # F-5ed15e0b: ranks by _delta_magnitude (the same non-numeric-safe
        # guard as show_outcome above) instead of raw abs(sum(...)) — a
        # corrupted/loaded save with a non-numeric delta must not crash the
        # end-of-run screen, the one screen the player can least afford to
        # lose.
        best = max(state.journal, key=lambda e: _delta_magnitude(e.deltas))
        if best.scene_title:
            summary += f"\n\nMost notable event: {best.scene_title}"

    console.print(Panel(Text(summary), title=title_text, border_style="bold", box=box.DOUBLE))


def show_route_choice(connections: list[tuple[str, str, int]]) -> str:
    """Show route choice when at a branching node.

    Offered ids are letters (A, B, C, ...) matching the engine/TUI CHOOSE
    contract. The prompt and the keys the player may press are the same
    document — do not claim 1-N.
    """
    console.print("\n  [bold]The trail forks.[/bold]")
    letters: list[str] = []
    by_key: dict[str, str] = {}
    for i, (node_id, name, dist) in enumerate(connections):
        letter = chr(65 + i)  # A, B, C, ...
        letters.append(letter)
        by_key[letter] = node_id
        console.print(f"  [bold]{letter}[/bold]. {escape(name)} ({dist} miles)")

    while True:
        answer = console.input("\n[bold]Which way? [/bold]").strip().upper()
        if answer in by_key:
            return by_key[answer]
        console.print(f"  [dim]Choose {', '.join(letters)}[/dim]")


def show_message(msg: str, style: str = "") -> None:
    """Show a simple message."""
    if style:
        console.print(f"  [{style}]{escape(msg)}[/{style}]")
    else:
        console.print(f"  {escape(msg)}")


def _bar(value: int, width: int = 20) -> str:
    """Create a simple text progress bar."""
    filled = int(value / 100 * width)
    empty = width - filled
    color = "green" if value > 60 else "yellow" if value > 30 else "red"
    return f"[{color}]{'█' * filled}{'░' * empty}[/{color}] {value}%"


def _find_node(state: RunState):
    for node in state.map_nodes:
        if node.node_id == state.location_id:
            return node
    return None
