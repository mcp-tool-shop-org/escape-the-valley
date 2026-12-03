"""Escape the Valley: Ledger Trail — Textual TUI.

Run:
    trail tui           # new game, GM off
    trail tui --continue # resume saved game
    # or: python -m escape_the_valley.tui_app

Keys:
    t travel | r rest | h hunt | p repair | c cycle pace
    1-7 choose option (A-G); e/f/g pick E/F/G
    Shift+J toggle journal drawer
    L ledger | V voice | ? help | q quit
"""

from __future__ import annotations

import concurrent.futures
import re
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Grid, Vertical, VerticalScroll
from textual.markup import escape
from textual.reactive import reactive
from textual.widgets import Footer, Header, Input, Markdown, Static
from textual.worker import WorkerState

from .backpack_ui import ScrollableText
from .resources import RESOURCE_CATALOG
from .ui import _supply_cue


# Matches backpack_ui._escape_dynamic (ledger-owned; duplicated here so
# exclusive ownership holds).
def _escape_dynamic(text: str) -> str:
    """Escape a fragment spliced into a markup template.

    ``textual.markup.escape`` only wraps complete tag-shaped runs. A leftover
    ``[`` (e.g. truncating ``rSender[/pwn]`` to ``rSender[...``) still opens a
    tag into the chrome and raises MarkupError. Neutralize those after escape.
    """
    return re.sub(r"(?<!\\)\[", r"\\[", escape(text))


# ── FrameState: the engine-to-UI contract ──────────────────────────

# A-D are the base camp actions; E/F/G are the conditional escape valves
# (Abandon Cargo / Desperate Repair / Hard Ration). They are reachable now
# (cli-tui-B-01).
ChoiceId = Literal["A", "B", "C", "D", "E", "F", "G"]


@dataclass
class Choice:
    id: ChoiceId
    label: str
    risk_hint: str = ""
    cost_hint: str = ""


@dataclass
class FrameState:
    """Renderable snapshot. No engine internals leak into this."""

    # Left column
    day: int = 1
    location: str = ""
    next_stop: str = ""
    weather: str = ""
    biome: str = ""
    pace: str = "Steady"
    wagon: str = ""
    party_summary: str = ""

    # F-42243a2c: run identity the handbook says the start screen shows.
    run_id: str = ""
    seed: int = 0
    gm_profile: str = ""
    doctrine: str = ""
    taboo: str = ""
    twists: list[str] = field(default_factory=list)

    # F-9f5f308e: morale 0-100 with the same LOW/CRITICAL bands as CLI.
    morale: int = 70
    morale_cue: str = ""

    supplies: dict[str, int] = field(default_factory=dict)

    # Center column
    route_ascii: str = ""
    narration: str = ""

    # Right column
    party_detail: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    # Bottom bar
    prompt_title: str = "Camp"
    prompt_text: str = "What will you do?"
    choices: list[Choice] = field(default_factory=list)

    # Journal
    journal: list[str] = field(default_factory=list)

    # Ledger Backpack
    backpack_status: str = ""

    # GM narration health (ENG-B-05 / gm-B-02 consumer). When the GM was asked
    # for narration but fell back to the engine's deterministic voice, the UI
    # shows a subtle, non-nagging signal so a degraded GM reads differently
    # from an intentionally terse one.
    gm_degraded: bool = False
    gm_degraded_reason: str = ""

    # ── End-of-run (EC-04 / FEAT-CLITUI-01) ─────────────────────────
    # Populated only when the run is over. The end screen renders the graded
    # ending (tier + facts), the GM epilogue, the run diagnostics, and the
    # trail ledger / XRPL postcard. None/empty while the run is live.
    game_over: bool = False
    victory: bool = False
    ending_tier: str = ""
    ending_headline: str = ""
    # Pre-rendered (label, value) rows for the facts table.
    ending_facts: list[tuple[str, str]] = field(default_factory=list)
    # The narrated epilogue (GM if available, deterministic floor otherwise).
    # Empty string means "not computed yet" (the worker is composing it).
    epilogue: str = ""
    # The trail ledger / XRPL postcard lines (read-only, from ledger.py).
    postcard_lines: list[str] = field(default_factory=list)
    # True when the postcard carries on-ledger receipts (backpack was used).
    is_postcard: bool = False
    # Run diagnostics (the data the CLI `stats` command computes).
    run_stats: list[tuple[str, str]] = field(default_factory=list)


# ── Widgets ─────────────────────────────────────────────────────────


class StatusPanel(ScrollableText):
    def update_from(self, s: FrameState) -> None:
        # F-2f661eea: every field below is engine/adapter-derived dynamic text
        # (not literal chrome), so it is escaped before interpolation. Only
        # the "Day N" header tag ([b]...[/b], hand-authored in this f-string)
        # is left as real markup. s.day is an int and cannot carry a stray
        # '[...]' tag, so it is not escaped.
        wagon = _escape_dynamic(s.wagon)
        if "(CRITICAL)" in s.wagon:
            wagon = f"[bold red]{wagon}[/]"
        elif "(LOW)" in s.wagon:
            wagon = f"[yellow]{wagon}[/]"
        seed_bit = f"  \u2022  seed {s.seed}" if s.seed else ""
        lines = [
            f"[b]Day {s.day}[/b]  \u2022  {_escape_dynamic(s.location)}{seed_bit}",
            f"Next: {_escape_dynamic(s.next_stop)}",
            f"{_escape_dynamic(s.weather)}  \u2022  {_escape_dynamic(s.biome)}",
            f"Pace: {_escape_dynamic(s.pace)}  (c cycles)",
        ]
        # Compact run-rules line: doctrine, taboo, twist names (F-42243a2c).
        rules_parts = []
        if s.doctrine:
            rules_parts.append(f"Doctrine: {_escape_dynamic(s.doctrine)}")
        if s.taboo:
            rules_parts.append(f"Taboo: {_escape_dynamic(s.taboo)}")
        if s.twists:
            names = ", ".join(_escape_dynamic(t) for t in s.twists)
            rules_parts.append(f"Twists: {names}")
        if rules_parts:
            lines.append(" \u2022 ".join(rules_parts))
        lines.extend([
            "",
            _escape_dynamic(s.party_summary),
            wagon,
        ])
        if s.backpack_status:
            lines.append("")
            lines.append(_escape_dynamic(s.backpack_status))
        self.update("\n".join(lines))


class SuppliesPanel(ScrollableText):
    # Display keys that belong to the GEAR category (for visual grouping)
    _GEAR_KEYS = {"PART", "ROPE", "TOOL", "BOOT"}
    _DEFS_BY_DISPLAY = {rdef.display: rdef for rdef in RESOURCE_CATALOG.values()}

    def update_from(self, s: FrameState) -> None:
        # F-61040cc4: color + (LOW)/(CRITICAL) from ResourceDef.warning_low,
        # not a hard-coded 5, so FOOD: 0 reads differently from FOOD: 50
        # even on a monochrome terminal.
        consumables = []
        gear = []
        for k, v in s.supplies.items():
            rdef = self._DEFS_BY_DISPLAY.get(k)
            warning_low = rdef.warning_low if rdef is not None else 5
            cue = _supply_cue(v, warning_low)
            label = f"{_escape_dynamic(k)}: {v}{cue}"
            if v <= 0:
                line = f"[bold red]{label}[/]"
            elif warning_low > 0 and v <= warning_low:
                line = f"[yellow]{label}[/]"
            else:
                line = label
            if k in self._GEAR_KEYS:
                gear.append(line)
            else:
                consumables.append(line)

        body = "[b]Supplies[/b]\n"
        if consumables:
            body += "\n".join(consumables)
        if gear:
            body += "\n\u2500\u2500\u2500\n"
            body += "\n".join(gear)
        self.update(body)


class MapPanel(ScrollableText):
    def update_from(self, s: FrameState) -> None:
        self.update("[b]Route[/b]\n" + _escape_dynamic(s.route_ascii))


class NarrationPanel(Markdown):
    can_focus = True
    BINDINGS = [
        Binding("up", "scroll_up", "Scroll Up", show=False),
        Binding("down", "scroll_down", "Scroll Down", show=False),
        Binding("pageup", "page_up", "Page Up", show=False),
        Binding("pagedown", "page_down", "Page Down", show=False),
        Binding("home", "scroll_home", "Scroll Home", show=False),
        Binding("end", "scroll_end", "Scroll End", show=False),
    ]

    # F-2f661eea: Markdown.update() is NOT affected by this finding's crash
    # class. Verified directly (inspect.getsource(Markdown.update) against
    # this repo's installed textual): it parses via MarkdownIt("gfm-like")
    # and builds Content from markdown-it-py tokens -- it never calls
    # Content.from_markup(), so a stray '[/...]' shape here cannot raise
    # MarkupError the way it does on the Static subclasses below. No escaping
    # needed for the three update() calls in this class.
    def update_from(self, s: FrameState) -> None:
        self.update(s.narration)

    # gm-feat-01: progressive streaming. While a GM scene/outcome narration
    # arrives token-by-token on the worker thread, the app marshals each delta
    # onto the UI thread and feeds it here so the player watches the storyteller
    # write. stream_reset() opens a fresh buffer; stream_append() grows it and
    # repaints. The final _render_all() (after the step completes) overwrites
    # this with the fully-parsed FrameState narration, so a streamed scene and a
    # non-streamed one converge on identical end text.
    def stream_reset(self) -> None:
        self._stream_text = ""
        self.update("")

    def stream_append(self, delta: str) -> None:
        self._stream_text = getattr(self, "_stream_text", "") + delta
        self.update(self._stream_text)


class PartyPanel(ScrollableText):
    def update_from(self, s: FrameState) -> None:
        member_lines = []
        for d in s.party_detail:
            esc = _escape_dynamic(d)
            if " \u2014 dead" in d or d.endswith("dead"):
                member_lines.append(f"[dim strikethrough]{esc}[/]")
            elif " (!)" in d:
                member_lines.append(f"[bold red]{esc}[/]")
            else:
                member_lines.append(esc)
        # F-9f5f308e: same Party header + morale/100 bands as ui.show_status.
        cue = _escape_dynamic(s.morale_cue)
        morale = f"Morale: {s.morale}/100{cue}"
        if s.morale <= 20:
            morale = f"[bold red]{morale}[/]"
        elif s.morale <= 40:
            morale = f"[yellow]{morale}[/]"
        body = f"[b]Party[/b]  {morale}\n" + "\n".join(member_lines)
        if s.warnings:
            body += "\n\n[b]Warnings[/b]\n"
            body += "\n".join(f"\u2022 {_escape_dynamic(w)}" for w in s.warnings)
        self.update(body)


class EventBar(Vertical):
    """Bottom prompt + scrollable choices + pinned persistent key footer."""

    DEFAULT_CSS = """
    EventBar {
        height: auto;
        min-height: 3;
        max-height: 6;
        padding: 0 1;
        border: none;
        border-top: none;
        background: #0f1620;
    }
    EventBar.-degraded {
        max-height: 8;
    }
    EventBar > #eventbar_scroll {
        height: auto;
        max-height: 4;
        overflow-y: auto;
    }
    EventBar > #eventbar_scroll > #eventbar_body {
        width: 1fr;
        height: auto;
    }
    EventBar > #eventbar_footer {
        width: 1fr;
        height: auto;
    }
    """

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._body = Static("", id="eventbar_body")
        self._footer = Static("", id="eventbar_footer")
        self._combined = Static("")

    def compose(self) -> ComposeResult:
        scroll = VerticalScroll(id="eventbar_scroll")
        scroll.can_focus = True
        with scroll:
            yield self._body
        yield self._footer

    @property
    def content(self):
        return self._combined.content

    @property
    def visual(self):
        return self._combined.visual

    def update(self, renderable: str = "") -> None:
        self._combined.update(renderable)
        self._body.update(renderable)
        self._footer.update("")

    def render_line(self, y: int):
        if self.is_mounted:
            try:
                scroll = self.query_one("#eventbar_scroll", VerticalScroll)
                scroll_h = scroll.size.height
                if 0 <= y < scroll_h and self._body.is_mounted:
                    off_y = y + int(round(scroll.scroll_offset.y))
                    if 0 <= off_y < self._body.size.height:
                        return self._body.render_line(off_y)
                footer_y = y - scroll_h
                if 0 <= footer_y < self._footer.size.height and self._footer.is_mounted:
                    return self._footer.render_line(footer_y)
            except Exception:
                pass
        return super().render_line(y)

    @staticmethod
    def _plain_choice_len(c: Choice) -> int:
        hint_parts = []
        if c.risk_hint:
            hint_parts.append(c.risk_hint)
        if c.cost_hint:
            hint_parts.append(c.cost_hint)
        extra = 4 + len("; ".join(hint_parts)) if hint_parts else 0
        return len(c.id) + 2 + len(c.label) + extra

    def update_from(
        self, s: FrameState, *, busy: bool = False, streaming: bool = False,
    ) -> None:
        if busy:
            # cli-tui-B-02: a step/ledger call is in flight on a worker thread.
            # Show a visible loading state so the UI never looks frozen, and
            # make it plain that input is paused.
            if streaming:
                msg = (
                    "[b]The storyteller is writing...[/b]\n"
                    "[dim]Watch the trail above \u2014 keys resume in a "
                    "moment.[/dim]"
                )
            else:
                msg = (
                    "[b]The storyteller is thinking...[/b]\n"
                    "[dim]Working \u2014 keys are paused for a moment.[/dim]"
                )
            self.set_class(False, "-degraded")
            self._combined.update(msg)
            self._body.update(msg)
            self._footer.update("")
            return

        # F-d4a8ed17: escape every EventChoiceInfo field from GM/engine JSON.
        choice_lines = []
        for c in s.choices:
            hints = []
            if c.risk_hint:
                hints.append(_escape_dynamic(c.risk_hint))
            if c.cost_hint:
                hints.append(_escape_dynamic(c.cost_hint))
            hint_txt = f"  ({'; '.join(hints)})" if hints else ""
            choice_lines.append(
                f"[b]{_escape_dynamic(c.id)}[/b]) {_escape_dynamic(c.label)}{hint_txt}"
            )

        # Compact two-column packing when adjacent choices fit available width;
        # fall back to one choice per line on narrow viewports (<76 cols).
        term_w = self.size.width or (self.app.size.width if self.is_attached else 80)
        avail = max(0, term_w - 6)
        packed_lines: list[str] = []
        idx = 0
        while idx < len(choice_lines):
            if (
                term_w >= 76
                and idx + 1 < len(choice_lines)
                and self._plain_choice_len(s.choices[idx])
                + 2
                + self._plain_choice_len(s.choices[idx + 1])
                <= avail
            ):
                packed_lines.append(f"{choice_lines[idx]}  {choice_lines[idx + 1]}")
                idx += 2
            else:
                packed_lines.append(choice_lines[idx])
                idx += 1

        choice_letters = (
            ", ".join(_escape_dynamic(c.id) for c in s.choices) if s.choices else ""
        )
        if s.choices:
            digit_keys = ", ".join(
                str(i) for i in range(1, len(s.choices) + 1)
            )
            pick_hint = f"Choose {digit_keys} ({choice_letters}). "
        else:
            pick_hint = ""
        hint_line = (
            f"[i]{pick_hint}Actions: t/r/h/p/c. "
            "L ledger \u2022 V voice \u2022 Shift+J journal \u2022 "
            "? help \u2022 q quit[/i]"
        )

        # gm-B-02 / ENG-B-05 / F-a0305eaf: surface actionable GM recovery hint.
        degraded_line = ""
        if s.gm_degraded:
            reason = (s.gm_degraded_reason or "").strip()
            detail = _escape_dynamic(reason) if reason else "the storyteller is quiet"
            degraded_line = (
                f"\n[dim]\u2022 Narration: engine fallback ({detail})[/dim]"
            )
        self.set_class(bool(s.gm_degraded), "-degraded")

        header = (
            f"[b]{_escape_dynamic(s.prompt_title)}[/b]  "
            f"{_escape_dynamic(s.prompt_text)}"
        )
        body = "\n".join(packed_lines)
        top_text = f"{header}\n{body}" if body else header
        bottom_text = f"{hint_line}{degraded_line}"

        self._combined.update(f"{top_text}\n{bottom_text}")
        self._body.update(top_text)
        self._footer.update(bottom_text)


class JournalDrawer(ScrollableText):
    """Toggle-able journal panel (right side drawer)."""

    def update_from(self, s: FrameState) -> None:
        # F-2f661eea: each journal line folds in JournalEntry.scene_title
        # (GM-authored, confirmed end-to-end from step_engine.py through
        # adapter.py:145) and choice_made -- escape the per-entry text, not
        # the "[b]Journal[/b]" header, which is literal chrome authored here.
        header = "[b]Journal[/b]  [dim]Esc to close, Up/Down to scroll[/dim]\n"
        if not s.journal:
            self.update(header + "No journal entries yet.")
            return
        lines = "\n".join(f"- {_escape_dynamic(entry)}" for entry in s.journal)
        self.update(header + lines)


class EndScreen(ScrollableText):
    """The end-of-run screen (EC-04 / FEAT-CLITUI-01).

    Replaces the old clinical cause-of-death line with an ending that feels like
    one: a tier-keyed banner, the graded result's facts, the GM-narrated
    epilogue (or its deterministic floor), the run diagnostics, and the trail
    ledger / XRPL postcard. Serious, not cute — period weight throughout.
    """

    # A short, period-appropriate caption per tier so the worst and best
    # endings read differently at a glance. Serious — never a score screen.
    _TIER_CAPTION = {
        "lost": "The valley kept its distance.",
        "pyrrhic": "Arrived — and counting the cost of arriving.",
        "weathered": "Worn thin, late, and still standing.",
        "triumphant": "Intact, on time, the vow unbroken.",
    }

    def update_from(self, s: FrameState) -> None:
        # The end screen only has content for a finished run; while the run is
        # live it stays hidden, so render nothing rather than a stale banner.
        if not s.game_over:
            self.update("")
            return

        lines: list[str] = []

        # Banner — victory or defeat, then the graded headline.
        if s.victory:
            lines.append("[b]THE VALLEY IS BEHIND YOU[/b]")
        else:
            lines.append("[b]THE TRAIL CLAIMS ANOTHER[/b]")
        # caption is looked up from the literal, hand-authored _TIER_CAPTION
        # dict above (four fixed strings + "" default) -- never GM/engine
        # text, so it is not escaped.
        caption = self._TIER_CAPTION.get(s.ending_tier, "")
        if caption:
            lines.append(f"[dim]{caption}[/dim]")
        if s.ending_headline:
            lines.append("")
            lines.append(_escape_dynamic(s.ending_headline))
        lines.append(
            "[dim]Up/Down to scroll \u2022 Press C to copy \u2022 q to close[/dim]"
        )

        # The epilogue — the storyteller's closing words. While the GM is still
        # composing it on the worker, show a quiet placeholder rather than a
        # blank gap. F-2f661eea: FrameState.epilogue is the confirmed
        # GM-authored (or deterministic-floor) free text this finding traced
        # end-to-end -- escaped here, at the point it is interpolated.
        epilogue = (s.epilogue or "").strip()
        headline = (s.ending_headline or "").strip()
        if headline and epilogue.startswith(headline):
            epilogue = epilogue[len(headline):].lstrip()
        if epilogue or not s.epilogue:
            lines.append("")
            lines.append("─" * 30)
            if epilogue:
                lines.append(_escape_dynamic(epilogue))
            else:
                lines.append("[dim]The storyteller gathers the last of it...[/dim]")
            lines.append("─" * 30)

        # The graded facts. label/value are always str (see
        # adapter.build_ending_facts) but can carry engine-derived free text
        # (e.g. a taboo description or cause of death) -- escaped.
        if s.ending_facts:
            lines.append("")
            lines.append("[b]The reckoning[/b]")
            for label, value in s.ending_facts:
                lines.append(f"  {_escape_dynamic(label)}: {_escape_dynamic(value)}")

        # Run diagnostics (the CLI `stats` data) -- same str/str shape.
        if s.run_stats:
            lines.append("")
            lines.append("[b]The run[/b]")
            for label, value in s.run_stats:
                lines.append(f"  {_escape_dynamic(label)}: {_escape_dynamic(value)}")

        # The trail ledger / XRPL postcard (ledger.py-built text lines).
        if s.postcard_lines:
            lines.append("")
            heading = "[b]Postcard (on-ledger)[/b]" if s.is_postcard else "[b]Trail ledger[/b]"
            lines.append(heading)
            for ln in s.postcard_lines:
                lines.append(_escape_dynamic(ln))

        lines.append("")
        if s.postcard_lines:
            lines.append(
                "[dim]Press C to copy this postcard to a file • "
                "q to close.[/dim]"
            )
        else:
            lines.append("[dim]Press q to close.[/dim]")

        self.update("\n".join(lines))


HELP_TEXT = """\
[b]Escape the Valley: Ledger Trail[/b]
[dim]Esc to close, Up/Down to scroll[/dim]

Keys:
\u2022 t Travel    \u2022 r Rest    \u2022 h Hunt    \u2022 p Repair
\u2022 c Cycle pace (Slow / Steady / Hard)
\u2022 1\u20137 Choose option (A\u2013G)
\u2022 e/f/g pick E/F/G when no overlay is open
\u2022 E/F/G are last-resort moves (Abandon Cargo, Desperate
  Repair, Hard Ration) \u2014 they appear only when things are dire
\u2022 Shift+J Toggle journal drawer
\u2022 L Toggle ledger menu
\u2022 V Toggle voice narration
\u2022 ? Help
\u2022 q Quit

The engine decides outcomes. The GM narrates.
"""


class HelpOverlay(ScrollableText):
    def on_mount(self) -> None:
        self.update(HELP_TEXT)


# ── App ─────────────────────────────────────────────────────────────


def _resolve_css_path() -> str:
    """Resolve tui.tcss for both a source checkout and a frozen PyInstaller
    onefile build (F-96d427ea).

    Textual's own CSS_PATH resolution (for a bare relative string) calls
    inspect.getfile() against the App subclass's module and resolves the
    stylesheet relative to that file's parent directory. That is correct for
    a normal install — pip/pipx unpack the whole ``escape_the_valley``
    package, so tui.tcss sits right next to this module on disk — but it is
    not something a frozen build can rely on: a PyInstaller onefile bundle
    stores pure-Python modules in an in-memory PYZ archive, not as real files,
    so there is no guarantee inspect.getfile() returns a path that exists on
    disk, or that its parent lines up with wherever the release workflow's
    ``--add-data`` actually extracted the stylesheet under sys._MEIPASS.

    Rather than trust that alignment, resolve explicitly: outside a frozen
    build, compute the exact same source-relative path Textual would have
    (so behavior for every existing install is unchanged); inside one, search
    the plausible extraction locations under sys._MEIPASS and use whichever
    one is actually present. This is the *application* half of the fix — the
    release workflow still has to ``--add-data`` the file for either
    candidate to exist; see the release-binaries.yml `Build binary` step.
    """
    source_default = Path(__file__).resolve().parent / "tui.tcss"

    meipass = getattr(sys, "_MEIPASS", None)
    if not getattr(sys, "frozen", False) or not meipass:
        return str(source_default)

    meipass_dir = Path(meipass)
    candidates = [
        # --add-data ".../tui.tcss<sep>escape_the_valley" (package-relative,
        # mirrors how --collect-data textual lays out that package's assets).
        meipass_dir / "escape_the_valley" / "tui.tcss",
        # --add-data ".../tui.tcss<sep>." (flat, dropped at the bundle root).
        meipass_dir / "tui.tcss",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    # Bundled nowhere we expect — fall back to the source-tree computation.
    # It won't exist either (that's the underlying bug), but it fails with
    # the same familiar "missing tui.tcss next to tui_app.py" shape rather
    # than a silently-wrong _MEIPASS guess.
    return str(source_default)


# Footer groups so q/?/t/r/h/p/1-7 remain visible at 80 columns
# (F-a0f79af3) instead of Rest collapsing to 'R' behind the palette key.
_CAMP_KEYS = Binding.Group("Camp", compact=True)
_CHOICE_KEYS = Binding.Group("A-G", compact=True)
# Stack the three columns only when they would each drop below ~20 cells.
# 80x24 (proof size) stays 3-col with 1fr 2fr 1fr; stacking there starves
# #left of rows and pushes #supplies onto the EventBar.
_HUD_STACK_WIDTH = 72


class LedgerTrailApp(App):
    TITLE = "Escape the Valley"
    SUB_TITLE = "Ledger Trail"
    CSS_PATH = _resolve_css_path()
    # Loaded after CSS_PATH, so these rules win over tui.tcss #main / #eventbar
    # without editing the stylesheet (outside this domain's owned globs).
    # #eventbar is fully specified here (height/max-height/padding/border/
    # background) so tui.tcss leftover `height: 9` + `border-top: tall` cannot
    # eat a content row of the max-height budget (F-23cf9a9a).
    CSS = """
    Screen {
        layers: base overlay;
        overflow-y: hidden;
    }
    #main {
        height: 1fr;
        grid-size: 3 1;
        grid-columns: 1fr 2fr 1fr;
        grid-rows: 1fr;
        padding: 0 1;
        grid-gutter: 0 1;
    }
    #main.-stack {
        layout: vertical;
        grid-size: 1 3;
        grid-columns: 1fr;
        grid-rows: 1fr 2fr 1fr;
        overflow-y: auto;
    }
    #left, #center, #right {
        border: none;
        padding: 0;
        height: 1fr;
        width: 100%;
        overflow-y: auto;
    }
    #main.-stack #left,
    #main.-stack #center,
    #main.-stack #right {
        height: auto;
        min-height: 0;
        overflow-y: hidden;
    }
    #status, #supplies {
        height: 1fr;
        min-height: 1;
        overflow-y: auto;
        padding: 0 1;
        border: round #223040;
    }
    #map {
        height: 1fr;
        min-height: 8;
        overflow-y: auto;
        padding: 0 1;
        border: round #223040;
    }
    #narration {
        height: 2fr;
        overflow-y: auto;
        padding: 0 1;
        border: round #223040;
    }
    #party {
        height: 1fr;
        overflow-y: auto;
        padding: 0 1;
        border: round #223040;
    }
    #main.-stack #status,
    #main.-stack #supplies,
    #main.-stack #map,
    #main.-stack #party {
        height: auto;
        min-height: 4;
        max-height: 9;
        border: none;
        border-bottom: solid #223040;
        padding: 0 1;
    }
    #main.-stack #narration {
        height: auto;
        min-height: 5;
        max-height: 10;
        border: none;
        border-bottom: solid #223040;
        padding: 0 1;
    }
    #eventbar {
        height: auto;
        min-height: 3;
        max-height: 6;
        padding: 0 1;
        border: none;
        border-top: none;
        background: #0f1620;
    }
    #eventbar.-degraded {
        max-height: 8;
    }
    #eventbar_scroll {
        height: auto;
        max-height: 4;
        overflow-y: auto;
    }
    #eventbar_body {
        width: 1fr;
        height: auto;
    }
    #eventbar_footer {
        width: 1fr;
        height: auto;
    }
    #eventbar_scroll:focus {
        border-left: thick #5ea8ff;
        padding-left: 1;
        background: #1a2738;
    }
    #help:focus,
    #journal:focus,
    #end_screen:focus,
    #ledger_menu:focus,
    #nudge:focus,
    #enable_flow:focus,
    #wallet_info:focus,
    #learn_more:focus,
    #parcel_notify:focus,
    #send_parcel:focus,
    #ledger_proof:focus,
    #status:focus,
    #supplies:focus,
    #map:focus,
    #narration:focus,
    #party:focus {
        border: round #5ea8ff;
    }
    #main.-stack #status:focus,
    #main.-stack #supplies:focus,
    #main.-stack #map:focus,
    #main.-stack #narration:focus,
    #main.-stack #party:focus {
        border: round #5ea8ff;
    }
    #overlays {
        layer: overlay;
        layers: modal drawer;
        visibility: hidden;
        display: none;
        width: 100%;
        height: 100%;
        padding: 1 0;
        background: transparent;
        align: center middle;
    }
    #overlays > * {
        visibility: visible;
    }
    #help {
        display: none;
        width: 70%;
        min-width: 44;
        max-width: 76;
        height: 75%;
        margin: 0;
        padding: 1 2;
        border: round #3a4b60;
        background: #0f1620;
        overflow-y: auto;
    }
    #journal {
        display: none;
        layer: drawer;
        dock: right;
        width: 40%;
        min-width: 30;
        max-width: 52;
        height: 100%;
        border: round #2a3440;
        background: #0f1620;
        padding: 1 2;
        overflow-y: auto;
    }
    #end_screen {
        display: none;
        width: 90%;
        height: 92%;
        margin: 0;
        padding: 1 3;
        border: round #3a4b60;
        background: #0b0f14;
        overflow-y: auto;
    }
    #ledger_menu {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 9;
        max-height: 75%;
        margin: 0;
        padding: 1 2;
        border: round #3a6040;
        background: #0f1620;
        overflow-y: auto;
    }
    #nudge {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 6;
        max-height: 55%;
        margin: 0;
        padding: 1 2;
        border: round #605a30;
        background: #0f1620;
        overflow-y: auto;
    }
    #enable_flow {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 6;
        max-height: 70%;
        margin: 0;
        padding: 1 2;
        border: round #3a6040;
        background: #0f1620;
        overflow-y: auto;
    }
    #wallet_info {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 9;
        max-height: 75%;
        margin: 0;
        padding: 1 2;
        border: round #3a4b60;
        background: #0f1620;
        overflow-y: auto;
    }
    #learn_more {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 9;
        max-height: 80%;
        margin: 0;
        padding: 1 2;
        border: round #3a4b60;
        background: #0f1620;
        overflow-y: auto;
    }
    #parcel_notify {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 6;
        max-height: 60%;
        margin: 0;
        padding: 1 2;
        border: round #604030;
        background: #0f1620;
        overflow-y: auto;
    }
    #send_parcel {
        display: none;
        width: 70%;
        min-width: 44;
        max-width: 64;
        height: auto;
        min-height: 6;
        max-height: 55%;
        margin: 0;
        padding: 1 2;
        border: round #3a6040;
        background: #0f1620;
        overflow-y: auto;
    }
    #parcel_input {
        display: none;
        width: 70%;
        min-width: 44;
        max-width: 64;
        margin: 0;
        border: round #3a6040;
        background: #0f1620;
    }
    #ledger_proof {
        display: none;
        width: 66%;
        min-width: 44;
        max-width: 72;
        height: auto;
        min-height: 9;
        max-height: 75%;
        margin: 0;
        padding: 1 2;
        border: round #3a4b60;
        background: #0f1620;
        overflow-y: auto;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("question_mark", "toggle_help", "Help"),
        Binding("J", "toggle_journal", "Journal", show=False),
        Binding("shift+j", "toggle_journal", "Journal", show=False),
        Binding("l", "toggle_ledger", "Ledger", show=False),
        Binding("L", "toggle_ledger", "Ledger", show=False),
        Binding("shift+l", "toggle_ledger", "Ledger", show=False),
        Binding("v", "toggle_voice", "Voice", show=False),
        Binding("V", "toggle_voice", "Voice", show=False),
        Binding("shift+v", "toggle_voice", "Voice", show=False),
        Binding("t", "intent('TRAVEL')", "Travel", group=_CAMP_KEYS),
        Binding("r", "intent('REST')", "Rest", group=_CAMP_KEYS),
        Binding("h", "intent('HUNT')", "Hunt", group=_CAMP_KEYS),
        Binding("p", "intent('REPAIR')", "Repair", group=_CAMP_KEYS),
        Binding("c", "change_pace", "Pace", group=_CAMP_KEYS),
        Binding("1", "choose('A')", "A", group=_CHOICE_KEYS),
        Binding("2", "choose('B')", "B", group=_CHOICE_KEYS),
        Binding("3", "choose('C')", "C", group=_CHOICE_KEYS),
        Binding("4", "choose('D')", "D", group=_CHOICE_KEYS),
        # cli-tui-B-01: the escape valves are reachable. 5/6/7 map to the
        # conditional E/F/G choices; e/f/g are handled in on_key (so they don't
        # collide with the ledger/nudge overlay letters) when no overlay is up.
        Binding("5", "choose('E')", "E", group=_CHOICE_KEYS),
        Binding("6", "choose('F')", "F", group=_CHOICE_KEYS),
        Binding("7", "choose('G')", "G", group=_CHOICE_KEYS),
    ]

    show_help: reactive[bool] = reactive(False)
    show_journal: reactive[bool] = reactive(False)
    # EC-04 / FEAT-CLITUI-01: the end-of-run screen. Shown once the engine
    # transitions to GAME_OVER; covers the play surface with the graded ending.
    show_end: reactive[bool] = reactive(False)
    show_ledger: reactive[bool] = reactive(False)
    show_nudge: reactive[bool] = reactive(False)
    show_enable_flow: reactive[bool] = reactive(False)
    show_wallet_info: reactive[bool] = reactive(False)
    show_learn_more: reactive[bool] = reactive(False)
    show_send_parcel: reactive[bool] = reactive(False)
    show_parcel_notify: reactive[bool] = reactive(False)
    show_ledger_proof: reactive[bool] = reactive(False)

    def __init__(
        self,
        engine=None,
        *,
        demo: bool = False,
        voice_config=None,
        resumed: bool = False,
    ) -> None:
        super().__init__()
        self._engine = engine
        self._demo = demo
        self._frame = FrameState()
        self._voice_config = voice_config
        self._voice_bridge = None
        self._voice_enabled = False
        # gm-B-06 consumer: latch so a runtime voice failure is announced to
        # the player exactly once, not on every subsequent step/tick.
        self._voice_failure_notified = False
        # cli-tui-B-09: True when this app was launched via `--continue`, so
        # on_mount can confirm which run + day the player picked back up.
        self._resumed = resumed
        # cli-tui-B-02: True while a blocking step()/ledger call runs on a
        # worker thread. Gameplay + ledger hotkeys are ignored while in flight
        # so queued keypresses don't pile up and double-step the engine.
        self._in_flight = False
        # gm-feat-01: streaming render. _streaming flips True on the FIRST
        # narration token of a step, so the event bar can drop the 'thinking'
        # state and the narration panel can begin showing prose as it is
        # written. The GM-off path and the deterministic fallback path never set
        # a token sink, so they render instantly with no streaming (no
        # regression). Set by _run_step, consumed by _on_narration_token.
        self._streaming = False
        self._gm_wrapped = False
        # The live token sink for the current step (None = no streaming this
        # step). Set by _arm_stream, cleared by _finish_step. Initialized here
        # so the GM wrapper and _finish_step can always read it safely.
        self._token_sink = None
        # EC-04: the narrated epilogue once computed (empty until then). Held on
        # the app so a frame re-sync after game-over re-applies it.
        self._epilogue_text = ""
        self._current_parcel = None
        self._unmounted = False
        self._worker_lock = threading.Lock()
        self._active_workers = 0
        self._engine_closed = False
        self._prior_focus = None
        self._active_modal_key: str | None = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Grid(id="main"):
            with Vertical(id="left"):
                yield StatusPanel(id="status")
                yield SuppliesPanel(id="supplies")

            with Vertical(id="center"):
                yield MapPanel(id="map")
                yield NarrationPanel(id="narration")

            with Vertical(id="right"):
                yield PartyPanel(id="party")

        yield EventBar(id="eventbar")

        with Container(id="overlays"):
            # EC-04 / FEAT-CLITUI-01: the full-screen end-of-run screen
            # sits first so help, journal, and ledger overlays paint above it.
            yield EndScreen(id="end_screen")
            yield HelpOverlay(id="help")
            yield JournalDrawer(id="journal")

            from .backpack_ui import (
                EnableFlowOverlay,
                LearnMoreOverlay,
                LedgerMenuOverlay,
                NudgeOverlay,
                ParcelNotification,
                ProofOverlay,
                SendParcelOverlay,
                WalletInfoOverlay,
            )

            yield LedgerMenuOverlay(id="ledger_menu")
            yield NudgeOverlay(id="nudge")
            yield EnableFlowOverlay(id="enable_flow")
            yield WalletInfoOverlay(id="wallet_info")
            yield LearnMoreOverlay(id="learn_more")
            yield SendParcelOverlay(id="send_parcel")
            # cli-tui-B-03: a real input so the send-parcel overlay is no
            # longer a dead end. Shown/hidden together with #send_parcel.
            # can_focus starts False so the hidden input doesn't steal initial
            # focus from the gameplay key bindings; it's enabled when shown.
            parcel_input = Input(
                placeholder="addr supply amt (Esc cancels)",
                id="parcel_input",
            )
            parcel_input.can_focus = False
            yield parcel_input
            yield ParcelNotification(id="parcel_notify")
            yield ProofOverlay(id="ledger_proof")

        yield Footer(show_command_palette=False, compact=True)

    def on_resize(self, event) -> None:
        self._reflow_hud()
        try:
            eventbar = self.query_one("#eventbar", EventBar)
            eventbar.update_from(
                self._frame, busy=self._in_flight, streaming=self._streaming,
            )
        except Exception:
            pass

    def _reflow_hud(self) -> None:
        """Stack the three HUD columns under ~100 cols (F-a0f79af3).

        Fixed ``grid-columns: 28 1fr 28`` collapses the map to ~10 cells at
        80 wide. Below ``_HUD_STACK_WIDTH`` the grid becomes a vertical stack
        so status, supplies, and the map keep a usable width; at 120+ the
        three-column layout with minmax tracks stays.
        """
        try:
            main = self.query_one("#main")
        except Exception:
            return
        main.set_class(self.size.width < _HUD_STACK_WIDTH, "-stack")

    def on_mount(self) -> None:
        self._reflow_hud()
        if self._engine:
            self._sync_frame()

        # Initialize voice bridge if configured. A --voice launch must
        # toast Voice ON or an honest fail (extra missing / worker dead)
        # — never silence, then a later V that claims Voice OFF.
        voice_requested = bool(
            self._voice_config and self._voice_config.enabled
        )
        if voice_requested:
            from .voice import VoiceBridge

            self._voice_bridge = VoiceBridge(self._voice_config)
            self._voice_enabled = self._voice_bridge.start()

        self._render_all()

        if voice_requested:
            if self._voice_enabled:
                self.notify("Voice ON", markup=False)
            else:
                self._notify_voice_unavailable()
            self._check_voice_health()

        # EC-04: if a finished run was loaded (the CLI normally refuses this,
        # but be robust), raise the end screen straight away.
        if self._engine and self._engine.state.game_over and not self.show_end:
            self._begin_end_screen()
            return

        # cli-tui-B-09: confirm a resumed run so the player knows the save
        # loaded and where they are, with a pointer to the help overlay.
        if self._resumed and self._engine:
            st = self._engine.state
            self.notify(
                f"Resumed run {st.run_id} -- Day {st.day}. Press ? for keys.",
                markup=False,
            )
        elif self._engine:
            # F-42243a2c: new-game mount names the seed, profile, doctrine,
            # taboo, and twists the survival guide says this run is using.
            st = self._engine.state
            profile = (
                st.gm_profile.value
                if hasattr(st.gm_profile, "value")
                else str(st.gm_profile)
            )
            twists = ", ".join(
                t.value if hasattr(t, "value") else str(t)
                for t in st.twists
            ) or "none"
            doctrine = st.doctrine or "none"
            taboo = st.taboo or "none"
            self.notify(
                f"Run {st.run_id} -- seed {st.seed} -- {profile}. "
                f"Doctrine: {doctrine}. Taboo: {taboo}. "
                f"Twists: {twists}. Press ? for keys.",
                markup=False,
            )

    def _sync_frame(self) -> None:
        """Pull a fresh FrameState from the engine."""
        from .adapter import state_to_frame

        self._frame = state_to_frame(self._engine)
        # EC-04: re-apply an already-computed epilogue. _sync_frame rebuilds the
        # frame from scratch (the adapter leaves epilogue empty on purpose,
        # since it can block), so without this a re-sync after the epilogue
        # landed would blank it back to the placeholder.
        epilogue = getattr(self, "_epilogue_text", "")
        if epilogue and self._frame.game_over:
            self._frame.epilogue = epilogue

    def _persist_engine_state(self, state=None) -> None:
        """Persist state respecting engine._autosave and engine._base_path."""
        if not self._engine:
            return
        target_state = state if state is not None else self._engine.state
        hook = getattr(self._engine, "_backpack_persist_hook", None)
        if callable(hook):
            hook(target_state)
            return
        if not getattr(self._engine, "_autosave", True):
            return
        from .save import save_game

        save_game(target_state, getattr(self._engine, "_base_path", None))

    def _persist_hook(self):
        """Return a persist callable bound to the engine's save configuration."""
        hook = getattr(self._engine, "_backpack_persist_hook", None)
        if callable(hook):
            return hook
        return self._persist_engine_state

    def _save(self) -> None:
        """Persist the current run to disk after a backpack/parcel mutation.

        Ledger actions don't route through StepEngine.step()'s autosave, so a
        wallet created via the ledger menu (or any settle/parcel change) would
        be lost on quit without this explicit write (cli-tui-001).
        """
        self._persist_engine_state()

    def _render_all(self) -> None:
        s = self._frame
        self.query_one("#status", StatusPanel).update_from(s)
        self.query_one("#supplies", SuppliesPanel).update_from(s)
        self.query_one("#map", MapPanel).update_from(s)
        self.query_one("#narration", NarrationPanel).update_from(s)
        self.query_one("#party", PartyPanel).update_from(s)
        # cli-tui-B-02: while a worker is running, the event bar shows a
        # loading state instead of the choices. Hide EventBar while EndScreen
        # is active so it never paints over the end-of-run screen.
        eventbar = self.query_one("#eventbar", EventBar)
        eventbar.display = not self.show_end
        eventbar.update_from(s, busy=self._in_flight)
        self.query_one("#journal", JournalDrawer).update_from(s)
        # EC-04 / FEAT-CLITUI-01: keep the end screen's content fresh (the GM
        # epilogue lands asynchronously, so this re-renders when it arrives).
        self.query_one("#end_screen", EndScreen).update_from(s)

        modal_overlays = (
            ("show_help", "#help", True),
            ("show_journal", "#journal", True),
            ("show_ledger", "#ledger_menu", True),
            ("show_nudge", "#nudge", False),
            ("show_enable_flow", "#enable_flow", True),
            ("show_wallet_info", "#wallet_info", True),
            ("show_learn_more", "#learn_more", True),
            ("show_send_parcel", "#send_parcel", False),
            ("show_parcel_notify", "#parcel_notify", True),
            ("show_ledger_proof", "#ledger_proof", True),
            ("show_end", "#end_screen", True),
        )
        overlay_widgets = []
        active_key: str | None = None
        focus_target = None
        for flag_name, sel, focusable in modal_overlays:
            visible = bool(getattr(self, flag_name))
            w = self.query_one(sel)
            w.display = visible
            if focusable or isinstance(w, ScrollableText):
                w.can_focus = visible
            overlay_widgets.append(w)
            if visible and active_key is None:
                active_key = sel.lstrip("#")
                if focusable:
                    focus_target = w

        # cli-tui-B-03: the parcel input rides with the send-parcel overlay.
        # It is only focusable while shown, so it never steals focus from the
        # gameplay keys when hidden.
        parcel_input = self.query_one("#parcel_input", Input)
        parcel_input.display = self.show_send_parcel
        parcel_input.can_focus = self.show_send_parcel
        if self.show_send_parcel:
            active_key = "parcel_input"
            focus_target = parcel_input

        self.query_one("#overlays").display = bool(active_key or self.show_end)

        try:
            prev_key = self._active_modal_key
            if active_key != prev_key:
                self._active_modal_key = active_key
                if active_key is not None:
                    cur = getattr(self, "focused", None)
                    if cur is not None and cur not in overlay_widgets and cur is not parcel_input:
                        self._prior_focus = cur
                    if focus_target is not None and getattr(focus_target, "can_focus", False):
                        self.set_focus(focus_target)
                else:
                    prior = self._prior_focus
                    self._prior_focus = None
                    cur = getattr(self, "focused", None)
                    if cur is None or cur in overlay_widgets or cur is parcel_input:
                        if (
                            prior is not None
                            and getattr(prior, "is_mounted", False)
                            and getattr(prior, "display", True)
                            and getattr(prior, "can_focus", False)
                        ):
                            self.set_focus(prior)
                        else:
                            self.set_focus(None)
        except Exception:
            pass

    def _enqueue_step_narration(self) -> None:
        """Extract narration for the latest step and check voice bridge health."""
        if self._voice_enabled and self._voice_bridge and self._engine:
            from .narration import extract_narration

            events = extract_narration(
                self._engine.msgs,
                self._engine.phase.value,
                warnings=self._frame.warnings,
            )
            for event in events:
                self._voice_bridge.enqueue(event)

        # gm-B-06 consumer: voice synth/playback runs on the bridge's own
        # worker thread, so an infra failure (no audio player, engine raised)
        # surfaces asynchronously — often a tick or two after the enqueue that
        # triggered it. Re-check the bridge status every step so the player is
        # told the storyteller went quiet, instead of a silent stale ON state.
        self._check_voice_health()

    def _after_step(self) -> None:
        """Sync frame, render, optionally narrate, and check nudge."""
        if self._unmounted:
            return
        self._sync_frame()
        self._render_all()

        # EC-04 / FEAT-CLITUI-01: the run just ended — raise the end screen and
        # kick off the (fallback-safe) GM epilogue. Done before the nudge check
        # so a death never pops the backpack nudge over the ending.
        if (
            self._engine
            and self._engine.state.game_over
            and not self.show_end
        ):
            self._begin_end_screen()
            self._enqueue_step_narration()
            return

        # Nudge: show once at first town if backpack not enabled/dismissed
        if self._engine:
            bp = self._engine.state.backpack
            if (
                not bp.enabled
                and not bp.nudge_dismissed
                and not bp.nudge_shown
            ):
                # Check if we just arrived at a town
                cur = None
                for n in self._engine.state.map_nodes:
                    if n.node_id == self._engine.state.location_id:
                        cur = n
                        break
                if cur and cur.is_town:
                    bp.nudge_shown = True
                    self.show_nudge = True
                    self._render_all()

            pending_parcel = next(
                (
                    p for p in bp.parcels
                    if not p.accepted and not p.parcel_id.startswith("refused:")
                ),
                None,
            )
            if pending_parcel is not None and not self.show_nudge:
                self.action_show_parcel(pending_parcel)

        self._enqueue_step_narration()

    def _voice_unavailable_message(self) -> str:
        """Honest next-step when voice was requested but is not running.

        Same copy as ``trail self-check``: pip-install the voice extra when
        it is missing, or ``last_error`` when the extra is present but dead.
        """
        status = self._voice_bridge.status() if self._voice_bridge else {}
        last_error = status.get("last_error")
        if last_error:
            return f"Voice not available - {last_error}"
        if status.get("installed"):
            return "Voice not available - unavailable"
        return 'Voice not available - pip install "escape-the-valley[voice]"'

    def _notify_voice_unavailable(self) -> None:
        """Tell the player voice is not running; latch so we do not nag."""
        self._voice_enabled = False
        self._voice_failure_notified = True
        self.notify(self._voice_unavailable_message(), markup=False)

    def _check_voice_health(self) -> None:
        """If the voice bridge is not available, notify once and disable.

        gm-B-06 consumer for VoiceBridge.status(): when voice was on for the
        player but the bridge self-disabled on a runtime audio failure
        (status()['available'] is False with a last_error), surface the reason
        a single time and flip the UI's _voice_enabled False so the footer /
        toggle state stop claiming voice is on.

        Also covers a missing extra (installed False, last_error None) so a
        ``--voice`` launch is as honest as a later V press.
        """
        bridge = self._voice_bridge
        if bridge is None or self._voice_failure_notified:
            return
        status = bridge.status()
        if status["available"]:
            return
        self._notify_voice_unavailable()
        # Reflect the quieted state in the event bar / footer immediately.
        self._render_all()

    def _close_engine_clients(self) -> None:
        """Close engine/GM clients safely once all worker threads finish."""
        with self._worker_lock:
            if self._engine_closed:
                return
            self._engine_closed = True
        if self._engine is not None:
            close_fn = getattr(self._engine, "close", None)
            if callable(close_fn):
                close_fn()
            else:
                gm = getattr(self._engine, "gm", None)
                gm_close = getattr(gm, "close", None)
                if callable(gm_close):
                    gm_close()

    def _enter_worker(self) -> None:
        with self._worker_lock:
            self._active_workers += 1

    def _leave_worker(self) -> None:
        with self._worker_lock:
            if self._active_workers > 0:
                self._active_workers -= 1
            should_close = self._unmounted and self._active_workers == 0
        if should_close:
            self._close_engine_clients()

    def _dispatch_ui(self, fn, *args) -> None:
        """Run a marshalled UI callback only while the app is mounted."""
        if self._unmounted:
            return
        try:
            fn(*args)
        except Exception as exc:
            from textual.css.query import NoMatches

            if self._unmounted or isinstance(exc, (RuntimeError, NoMatches)):
                return
            raise

    def _call_ui(self, fn, *args) -> None:
        """Marshal a UI callback safely, ignoring teardown errors."""
        if self._unmounted:
            return
        try:
            self.call_from_thread(self._dispatch_ui, fn, *args)
        except (RuntimeError, concurrent.futures.CancelledError):
            return

    def on_unmount(self) -> None:
        """Clean shutdown of voice worker, workers, and engine clients."""
        self._unmounted = True
        workers = getattr(self, "workers", None)
        if workers is not None:
            try:
                workers.cancel_all()
            except Exception:
                pass
        if self._voice_bridge:
            self._voice_bridge.stop()
        with self._worker_lock:
            idle = self._active_workers == 0
        if idle:
            self._close_engine_clients()

    def _any_overlay_open(self, *, include_nudge: bool = True) -> bool:
        """True when the journal drawer or a blocking overlay is visible."""
        return any([
            self.show_help,
            self.show_journal,
            self.show_ledger,
            include_nudge and self.show_nudge,
            self.show_enable_flow,
            self.show_wallet_info,
            self.show_learn_more,
            self.show_send_parcel,
            self.show_parcel_notify,
            self.show_ledger_proof,
        ])

    def action_toggle_help(self) -> None:
        was_open = self.show_help
        self._close_all_overlays()
        self.show_help = not was_open
        self._render_all()

    def action_toggle_journal(self) -> None:
        was_open = self.show_journal
        self._close_all_overlays()
        self.show_journal = not was_open
        self._render_all()

    def action_toggle_voice(self) -> None:
        """Toggle voice narration on/off."""
        if self._voice_bridge is None:
            from .voice import VoiceBridge, VoiceConfig

            config = self._voice_config or VoiceConfig(enabled=True)
            config.enabled = True
            self._voice_bridge = VoiceBridge(config)
            self._voice_enabled = self._voice_bridge.start()
            if not self._voice_enabled:
                self._notify_voice_unavailable()
                return
            self.notify("Voice ON", markup=False)
            return

        # A constructed-but-dead bridge (failed --voice start) must never
        # report Voice OFF: toggle() would just flip config.enabled and lie.
        status = self._voice_bridge.status()
        if not status.get("available"):
            self.notify(self._voice_unavailable_message(), markup=False)
            self._voice_enabled = False
            self._voice_failure_notified = True
            return

        was_enabled = bool(self._voice_bridge.config.enabled)
        new_state = self._voice_bridge.toggle()
        self._voice_enabled = new_state
        if new_state:
            self.notify("Voice ON", markup=False)
            return
        if was_enabled:
            self.notify("Voice OFF", markup=False)
            return
        self._notify_voice_unavailable()

    def action_choose(self, choice_id: str) -> None:
        """Resolve a visible choice (A-G) to an intent and step the engine.

        In CAMP phase, the conditional escape valves E/F/G map to their own
        IntentActions via the shared camp_choices() table (cli-tui-B-01); a
        valve letter the gate hasn't opened resolves to nothing and is
        ignored. In EVENT/ROUTE phase the engine consumes the raw CHOOSE id,
        but only if it is one of the choices actually offered this frame
        (F-133540bb) — mirroring CAMP's own 'ungated letter is ignored'
        behavior instead of forwarding a phantom choice_id the player never
        saw (all seven digit bindings stay live regardless of phase, and a
        2-3 option EVENT/ROUTE frame never fills all seven).
        """
        # On the end screen the gameplay choice keys (1-7 / e-g) are dead: the
        # run is over and StepEngine.step short-circuits at GAME_OVER anyway, so
        # dispatching a step worker here only spins a wasted thread + a redundant
        # re-render. Make an end-screen gameplay keypress a clean no-op without
        # disturbing the keys that DO work there (quit/journal/help/copy/close).
        # #30 D1: show_nudge is a non-modal offer that closes on gameplay (_run_step).
        if self.show_end or self._any_overlay_open(include_nudge=False):
            return
        if not self._engine or self._in_flight:
            return

        from .intent import GamePhase, IntentAction, PlayerIntent

        if self._engine.phase == GamePhase.CAMP:
            from .adapter import camp_choice_intent

            action = camp_choice_intent(self._engine.state, choice_id)
            if action is None:
                return
            intent = PlayerIntent(action=action)
        else:
            # F-133540bb: the seven digit/letter choice bindings are always
            # active, but a typical EVENT/ROUTE frame only ever offers 2-4
            # choices. Validate against what the frame is actually showing
            # instead of trusting the engine to reject an unlisted id — an
            # unguarded id either raises inside StepEngine.step (feeding the
            # worker-exception hang, F-9c0e7613) or silently resolves to an
            # option the player never picked.
            offered = {c.id for c in self._frame.choices}
            if choice_id not in offered:
                return
            intent = PlayerIntent(
                action=IntentAction.CHOOSE,
                choice_id=choice_id,
            )
        self._run_step(intent)

    def action_intent(self, intent_str: str) -> None:
        """Map hotkeys t/r/h/p to engine intents."""
        # End-screen gameplay keys are a no-op (see action_choose): the run is
        # over, so t/r/h/p should not dispatch a step worker behind the ending.
        # #30 D1: show_nudge is a non-modal offer that closes on gameplay (_run_step).
        if self.show_end or self._any_overlay_open(include_nudge=False):
            return
        if not self._engine or self._in_flight:
            return

        from .intent import GamePhase, IntentAction, PlayerIntent

        # If in EVENT or ROUTE phase, only CHOOSE is valid
        if self._engine.phase in (
            GamePhase.EVENT, GamePhase.ROUTE,
        ):
            mapping = {
                "TRAVEL": "A",
                "REST": "B",
                "HUNT": "C",
                "REPAIR": "D",
            }
            cid = mapping.get(intent_str)
            if cid:
                self.action_choose(cid)
            return

        # CAMP phase — direct intent
        action_map = {
            "TRAVEL": IntentAction.TRAVEL,
            "REST": IntentAction.REST,
            "HUNT": IntentAction.HUNT,
            "REPAIR": IntentAction.REPAIR,
        }
        action = action_map.get(intent_str)
        if not action:
            return

        self._run_step(PlayerIntent(action=action))

    def action_change_pace(self) -> None:
        """Cycle Slow → Steady → Hard through StepEngine.CHANGE_PACE.

        F-f50297bc: the recommended TUI never wired the existing camp
        intent. ``c`` is the live control; the engine's pace enum is the
        only system. On the end screen ``c`` still copies the postcard.
        """
        if self.show_end:
            self.action_copy_postcard()
            return
        if self._any_overlay_open(include_nudge=False):
            return
        if not self._engine or self._in_flight:
            return

        from .intent import GamePhase, IntentAction, PlayerIntent
        from .models import Pace

        if self._engine.phase != GamePhase.CAMP:
            return

        order = (Pace.SLOW, Pace.STEADY, Pace.HARD)
        current = self._engine.state.wagon.pace
        try:
            idx = order.index(current)
        except ValueError:
            idx = order.index(Pace.STEADY)
        nxt = order[(idx + 1) % len(order)]
        self._run_step(PlayerIntent(action=IntentAction.CHANGE_PACE, pace=nxt.value))

    # ── Worker-driven stepping (cli-tui-B-02) ──────────────────────

    def _run_step(self, intent) -> None:
        """Dispatch one engine step onto a worker thread.

        step() can block for tens of seconds on a GM/network call. Running it
        on the Textual UI thread froze the whole interface (cli-tui-B-02).
        Here we flip into a visible 'thinking' state, ignore further hotkeys,
        and hand the blocking call to a thread worker. The GM-off path is
        identical in behavior — it just returns fast.

        gm-feat-01: before the step runs we arm the GM streaming sink so the
        scene/outcome narration is shown progressively (see
        _install_gm_stream_wrapper / _on_narration_token). The sink is a no-op
        whenever the GM is disabled or falls back, so the GM-off and fallback
        paths render instantly with no streaming.
        """
        # #30 D1: the first-town backpack nudge is a one-time offer, not a
        # modal. Once the player plays on, close it so its E (enable) key
        # does not shadow the E escape valve. It was already marked shown
        # when it opened, so it never reappears; "Not now" stays separate.
        if self.show_nudge:
            self.show_nudge = False

        # If there is no live App event loop (unit tests calling the action
        # directly), run synchronously so existing call sites keep working.
        if not self._has_worker_runtime():
            self._engine.step(intent)
            self._after_step()
            return

        self._in_flight = True
        self._streaming = False
        self._arm_stream()
        self._render_all()
        self._step_worker(intent)

    def _arm_stream(self) -> None:
        """Arm the per-step GM token sink (gm-feat-01).

        Installs (once) a thin wrapper around the engine's GMClient
        scene/outcome generators that injects our on_token callback, then sets
        the live sink for this step. When the GM is disabled, unreachable, or
        produces nothing usable, no token ever flows and the narration is
        rendered in one shot by the post-step _render_all — so the fallback and
        GM-off paths are unchanged.
        """
        self._install_gm_stream_wrapper()
        self._token_sink = self._on_narration_token

    def _install_gm_stream_wrapper(self) -> None:
        """Wrap the engine's GMClient generators to inject on_token (idempotent).

        gm-feat-01: the StepEngine calls gm.generate_scene/outcome without an
        on_token callback. Rather than reach into the engine (out of cli-tui
        ownership), we wrap the GMClient instance the engine already holds so
        that — only when a live token sink is set for the current step — the
        streaming code path in gm.py fires. With no sink set the wrappers pass
        on_token=None, i.e. the exact non-streamed round-trip. The wrap is a
        plain delegation, so retries / tone-lint / fallback-never-bricks all
        live untouched in gm.py.
        """
        gm = getattr(self._engine, "gm", None)
        if gm is None or self._gm_wrapped:
            return

        orig_scene = gm.generate_scene
        orig_outcome = gm.generate_outcome

        def scene(*args, **kwargs):
            kwargs.setdefault("on_token", self._token_sink)
            return orig_scene(*args, **kwargs)

        def outcome(*args, **kwargs):
            kwargs.setdefault("on_token", self._token_sink)
            return orig_outcome(*args, **kwargs)

        gm.generate_scene = scene
        gm.generate_outcome = outcome
        self._gm_wrapped = True

    def _on_narration_token(self, delta: str) -> None:
        if not delta or self._unmounted:
            return
        try:
            self.call_from_thread(self._apply_narration_token, delta)
        except (RuntimeError, concurrent.futures.CancelledError, Exception):
            # No live loop / torn down (defensive): drop the delta; the final
            # render still paints the complete narration.
            pass

    def _apply_narration_token(self, delta: str) -> None:
        """UI-thread half of streaming: grow the narration panel (gm-feat-01)."""
        if self._unmounted:
            return
        first = not self._streaming
        self._streaming = True
        panel = self.query_one("#narration", NarrationPanel)
        if first:
            # First token: leave 'thinking' behind and open a fresh buffer.
            panel.stream_reset()
            # Repaint the event bar so the busy 'thinking' line yields to the
            # streaming state (the choices are still withheld until completion).
            self.query_one("#eventbar", EventBar).update_from(
                self._frame, busy=True, streaming=True,
            )
        panel.stream_append(delta)

    # ── End-of-run screen (EC-04 / FEAT-CLITUI-01) ─────────────────

    def _begin_end_screen(self) -> None:
        """Raise the end screen and compute the GM epilogue (fallback-safe).

        The graded ending, postcard, and diagnostics are already on the frame
        (populated by the adapter) and render instantly. The GM epilogue can
        block on a network round-trip, so it is computed on a worker thread and
        filled in by _finish_epilogue. generate_epilogue NEVER returns None — it
        falls back to a deterministic floor — so a dead/disabled GM still yields
        a real ending, just without the narrated dressing.
        """
        self._close_all_overlays()
        self.show_end = True
        self._render_all()

        ending = self._engine.state.ending
        if ending is None:
            # Defensive: recompute deterministically so the worker always has an
            # EndingResult to narrate (the adapter does the same).
            from .step_engine import compute_ending

            ending = compute_ending(self._engine.state)

        if not self._has_worker_runtime():
            self._epilogue_blocking(ending)
            return
        self._epilogue_worker(ending)

    def _epilogue_blocking(self, ending) -> None:
        """Synchronous epilogue (unit tests / no live loop)."""
        text = self._compute_epilogue(ending)
        self._finish_epilogue(text)

    @work(thread=True, exclusive=True, group="epilogue", exit_on_error=False)
    def _epilogue_worker(self, ending) -> None:
        self._enter_worker()
        try:
            try:
                text = self._compute_epilogue(ending)
            except Exception as exc:
                self._call_ui(self._worker_failed, "epilogue", exc)
                return
            self._call_ui(self._finish_epilogue, text)
        finally:
            self._leave_worker()

    def _compute_epilogue(self, ending) -> str:
        """Call the (fallback-safe) GM epilogue API; never raises, never None.

        gm.generate_epilogue computes a deterministic floor first and only
        dresses it up if the GM is reachable, so this is safe to call with the
        GM off. Any unexpected error still degrades to the deterministic floor
        rather than leaving the end screen blank.
        """
        gm = getattr(self._engine, "gm", None)
        if gm is None:
            from .gm import build_deterministic_epilogue

            return build_deterministic_epilogue(self._engine.state, ending)
        try:
            return gm.generate_epilogue(self._engine.state, ending)
        except Exception:
            from .gm import build_deterministic_epilogue

            return build_deterministic_epilogue(self._engine.state, ending)

    def _finish_epilogue(self, text: str) -> None:
        """UI-thread completion: store the epilogue and repaint the end screen."""
        self._epilogue_text = text
        self._frame.epilogue = text
        self._render_all()

    def action_copy_postcard(self) -> None:
        """Export the end-of-run postcard to a file and tell the player the path.

        FEAT-CLITUI-01: the share path. Writes .trail/postcard-<run_id>.txt as
        plain UTF-8 (no Rich markup), the same file the `trail postcard --save`
        CLI command writes, then notifies with the path so the player can hand
        it to a friend. A write failure is reported rather than silently lost.
        """
        if not self._engine or not self.show_end:
            return
        if not self._frame.postcard_lines:
            self.notify("No postcard to copy for this run.", markup=False)
            return
        from .cli import write_postcard_file

        try:
            base_path = getattr(self._engine, "_base_path", None)
            if base_path is not None:
                path = write_postcard_file(
                    self._engine.state,
                    self._frame.postcard_lines,
                    base_path=base_path,
                )
            else:
                path = write_postcard_file(
                    self._engine.state, self._frame.postcard_lines,
                )
        except OSError as e:
            self.notify(f"Could not write postcard: {e}", markup=False)
            return
        self.notify(f"Postcard saved to {path}", markup=False)

    def _has_worker_runtime(self) -> bool:
        """True only when a real Textual event loop is driving this App.

        Unit tests build the App without run()/run_test() and call actions
        directly; in that case run_worker/call_from_thread have no loop to
        target, so we fall back to a synchronous step.
        """
        try:
            return bool(self.is_running)
        except Exception:
            return False

    # ── Worker failure recovery (F-9c0e7613) ────────────────────────
    #
    # None of the five @work(thread=True) workers below used to catch
    # exceptions from their blocking call before invoking call_from_thread on
    # their finish_* handler. Every mutating action handler is gated on
    # 'not self._in_flight', and that flag was only ever cleared from inside
    # a finish_* handler — so a raise (a save-to-disk failure, a corrupted
    # -state KeyError, an XRPL client error, an unexpected GM/network
    # exception) skipped straight past the completion step and the entire
    # input surface froze forever, with Textual's default exit_on_error=True
    # handling on top of that turning the same raise into a hard app crash
    # instead. Both outcomes are worse than telling the player plainly and
    # staying interactive.
    def _worker_failed(self, context: str, exc: BaseException) -> None:
        """UI-thread failure completion shared by every worker below.

        Every worker's except-block calls this via call_from_thread instead
        of letting the exception escape: clear the busy flag so the input
        surface is never stuck, tell the player what happened (their last
        autosave is untouched — this only aborts the in-flight action), and
        repaint immediately.

        F-2f661eea: notify() only queues its message via post_message() — it
        does not paint synchronously. Textual dispatches that queued message
        on a later pump tick, so if the _render_all() below were to raise
        (e.g. a still-poisoned frame from some field this wave didn't know to
        escape), the app tears down before the queued notification is ever
        shown: the exact "recovery path re-crashes itself" failure this
        finding traced end-to-end. _render_all is therefore wrapped so this
        method — the one place that exists to guarantee the player is told
        something and the input surface is freed — can never itself be the
        second crash.
        """
        self._in_flight = False
        self._token_sink = None
        self._streaming = False
        try:
            if self.show_enable_flow:
                from .backpack_ui import EnableFlowOverlay

                self.query_one("#enable_flow", EnableFlowOverlay).show_failure(
                    str(exc)
                )
            if self.show_send_parcel:
                from .backpack_ui import SendParcelOverlay

                self.query_one("#send_parcel", SendParcelOverlay).show_failure(
                    str(exc)
                )
            if self.show_wallet_info:
                from .backpack_ui import WalletInfoOverlay

                self.query_one("#wallet_info", WalletInfoOverlay).update(
                    f"[b]Wallet Info failed[/b]\n[b]Esc[/b] to close.\n\n"
                    f"{_escape_dynamic(str(exc))}"
                )
            if self.show_ledger_proof:
                from .backpack_ui import ProofOverlay

                self.query_one("#ledger_proof", ProofOverlay).update(
                    f"[b]Ledger Proof failed[/b]\n[b]Esc[/b] to close.\n\n"
                    f"{_escape_dynamic(str(exc))}"
                )
        except Exception:
            pass
        self.notify(
            f"Something went wrong ({context}): {exc}. "
            "Your last save is intact.",
            severity="error",
            timeout=8,
            markup=False,
        )
        try:
            self._render_all()
        except Exception:
            # Degrade to "notification queued, screen possibly stale" rather
            # than a second, silent crash that tears down the message pump
            # before that notification is ever dispatched. self._in_flight is
            # already cleared above, so the input surface is not stuck even
            # if this repaint could not complete.
            pass

    def on_worker_state_changed(self, event) -> None:
        """Belt-and-suspenders net: fail safe even without per-worker discipline.

        Every current worker already catches its own exceptions (below) and
        routes to _worker_failed directly, so in normal operation this should
        never observe WorkerState.ERROR. It exists so a *future* worker added
        without that discipline still unfreezes _in_flight and tells the
        player, instead of leaving the input surface stuck forever — which is
        only meaningful because every worker below also sets
        exit_on_error=False, so Textual's default 'crash the whole app on an
        unhandled worker exception' handling never pre-empts this recovery.
        """
        if self._unmounted or event.state is not WorkerState.ERROR:
            return
        worker = event.worker
        error = worker.error or RuntimeError("unknown worker failure")
        self._worker_failed(worker.name or "background task", error)

    # _in_flight invariant (read before touching any @work worker below):
    #   * exclusive=True is PER-GROUP. The "step" group (gameplay step) and the
    #     "ledger" group (enable/settle/wallet_info/send_parcel/proof) are SEPARATE
    #     groups, so Textual will happily run one of each concurrently — its
    #     exclusivity only cancels a prior worker in the SAME group.
    #   * The cross-action guard (a gameplay step must not race a ledger call,
    #     and vice versa) is therefore NOT provided by exclusive=True. It is the
    #     single self._in_flight flag, checked at the top of every dispatching
    #     action handler and cleared in each _finish_* completion.
    #   * That flag is safe as a plain bool ONLY because every action handler
    #     runs on the single-threaded Textual event loop, so the read-check and
    #     the write (self._in_flight = True) are never interleaved across
    #     actions. The workers themselves only ever flip it back to False via
    #     call_from_thread, i.e. marshalled back onto that same loop.
    @work(thread=True, exclusive=True, group="step", exit_on_error=False)
    def _step_worker(self, intent) -> None:
        """Thread worker: the actual blocking engine step + frame sync."""
        self._enter_worker()
        try:
            try:
                self._engine.step(intent)
            except Exception as exc:
                self._call_ui(self._worker_failed, "step", exc)
                return
            # Marshal all widget/state mutations back onto the UI thread.
            self._call_ui(self._finish_step)
        finally:
            self._leave_worker()

    def _finish_step(self) -> None:
        """UI-thread completion: clear busy state, sync, render, narrate."""
        self._in_flight = False
        # gm-feat-01: disarm the streaming sink and clear the flag so the next
        # step starts clean. _after_step's _render_all repaints the narration
        # panel from the fully-parsed FrameState, overwriting any streamed
        # partial with the final text (streamed and non-streamed converge).
        self._token_sink = None
        self._streaming = False
        self._after_step()

    # ── Ledger Backpack actions ────────────────────────────────────

    def action_toggle_ledger(self) -> None:
        """Toggle the ledger menu overlay."""
        was_open = self.show_ledger
        self._close_all_overlays()
        self.show_ledger = not was_open
        if self.show_ledger and self._engine:
            from .backpack_ui import LedgerMenuOverlay

            self.query_one(
                "#ledger_menu", LedgerMenuOverlay,
            ).update_from_state(self._engine.state.backpack.enabled)
        self._render_all()

    def action_ledger_enable(self) -> None:
        """Start the backpack enable flow.

        cli-tui-B-02 / ledger-B01: enabling creates testnet wallets, which can
        block for 30-60s. Run that round-trip on a worker thread with the
        enable-flow overlay's progress state visible, so the UI never freezes.
        """
        if not self._engine or self._in_flight:
            return

        self._close_all_overlays()
        self.show_enable_flow = True
        self._render_all()

        from .backpack_ui import EnableFlowOverlay

        overlay = self.query_one("#enable_flow", EnableFlowOverlay)
        overlay.show_progress()

        if not self._has_worker_runtime():
            # Synchronous fallback (unit tests / no live loop).
            self._enable_blocking()
            return

        self._in_flight = True
        self._enable_worker()

    def _enable_blocking(self):
        """The blocking enable round-trip. Returns the EnableResult."""
        from .backpack import BackpackManager
        from .backpack_models import has_partial_backpack_setup

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            result = mgr.enable(self._engine.state)
        finally:
            mgr.close()
        if result.success or has_partial_backpack_setup(self._engine.state.backpack):
            self._save()
        self._finish_enable(result)
        return result

    @work(thread=True, exclusive=True, group="ledger", exit_on_error=False)
    def _enable_worker(self) -> None:
        from .backpack import BackpackManager
        from .backpack_models import has_partial_backpack_setup

        self._enter_worker()
        try:
            try:
                mgr = BackpackManager(persist=self._persist_hook())
                try:
                    result = mgr.enable(self._engine.state)
                finally:
                    mgr.close()
                if result.success or has_partial_backpack_setup(self._engine.state.backpack):
                    self._save()
            except Exception as exc:
                if has_partial_backpack_setup(self._engine.state.backpack):
                    try:
                        self._save()
                    except Exception:
                        pass
                self._call_ui(self._worker_failed, "ledger enable", exc)
                return
            self._call_ui(self._finish_enable, result)
        finally:
            self._leave_worker()

    def _finish_enable(self, result) -> None:
        """UI-thread completion for the enable flow."""
        self._in_flight = False
        from .backpack_ui import EnableFlowOverlay

        self._close_all_overlays()
        self.show_enable_flow = True
        overlay = self.query_one("#enable_flow", EnableFlowOverlay)
        if result.success:
            overlay.show_success(result.wallet_address)
            self.notify("Ledger Backpack enabled", markup=False)
        else:
            overlay.show_failure(result.message)
        self._sync_frame()
        self._render_all()

    def action_ledger_disable(self) -> None:
        """Disable the backpack."""
        # Serialize against any in-flight worker: disable mutates state and
        # _save()s synchronously, so racing it with a step/ledger worker could
        # persist a torn snapshot. The _in_flight flag is the cross-action
        # guard (see the worker-invariant note above).
        if not self._engine or self._in_flight:
            return

        from .backpack import BackpackManager

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            mgr.disable(self._engine.state)
        finally:
            mgr.close()
        self._save()

        self._close_all_overlays()
        self._sync_frame()
        self._render_all()
        self.notify("Ledger Backpack disabled", markup=False)

    def action_ledger_settle(self) -> None:
        """Manual settlement.

        cli-tui-B-02 / ledger-B01: settlement submits to the testnet and can
        block; run it on a worker thread with the busy state visible.
        """
        if not self._engine or self._in_flight:
            return

        cur = None
        for n in self._engine.state.map_nodes:
            if n.node_id == self._engine.state.location_id:
                cur = n
                break
        location = cur.name if cur else "Unknown"

        if not self._has_worker_runtime():
            self._settle_blocking(location)
            return

        self._in_flight = True
        self._close_all_overlays()
        self._render_all()
        self._settle_worker(location)

    def _settle_blocking(self, location: str):
        from .backpack import BackpackManager

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            result = mgr.settle(self._engine.state, location)
        finally:
            mgr.close()
        self._save()
        self._finish_settle(result)
        return result

    @work(thread=True, exclusive=True, group="ledger", exit_on_error=False)
    def _settle_worker(self, location: str) -> None:
        from .backpack import BackpackManager

        self._enter_worker()
        try:
            try:
                mgr = BackpackManager(persist=self._persist_hook())
                try:
                    result = mgr.settle(self._engine.state, location)
                finally:
                    mgr.close()
                self._save()
            except Exception as exc:
                self._call_ui(self._worker_failed, "ledger settle", exc)
                return
            self._call_ui(self._finish_settle, result)
        finally:
            self._leave_worker()

    def _finish_settle(self, result) -> None:
        self._in_flight = False
        self.notify(result.message, markup=False)
        self._sync_frame()
        self._render_all()

    def action_wallet_info(self) -> None:
        """Show wallet info overlay.

        cli-tui-B-02 / ledger-B01: wallet_info reads balances from the testnet
        and can block; run it on a worker with a loading state.
        """
        if not self._engine or self._in_flight:
            return

        if not self._has_worker_runtime():
            self._wallet_info_blocking()
            return

        self._in_flight = True
        self._close_all_overlays()
        self.show_wallet_info = True
        from .backpack_ui import WalletInfoOverlay

        self.query_one("#wallet_info", WalletInfoOverlay).update(
            "[b]Wallet Info[/b]\n\nReading the ledger..."
        )
        self._render_all()
        self._wallet_info_worker()

    def _wallet_info_blocking(self):
        from .backpack import BackpackManager

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            info = mgr.wallet_info(self._engine.state)
        finally:
            mgr.close()
        self._finish_wallet_info(info)
        return info

    @work(thread=True, exclusive=True, group="ledger", exit_on_error=False)
    def _wallet_info_worker(self) -> None:
        from .backpack import BackpackManager

        self._enter_worker()
        try:
            try:
                mgr = BackpackManager(persist=self._persist_hook())
                try:
                    info = mgr.wallet_info(self._engine.state)
                finally:
                    mgr.close()
            except Exception as exc:
                self._call_ui(self._worker_failed, "wallet info", exc)
                return
            self._call_ui(self._finish_wallet_info, info)
        finally:
            self._leave_worker()

    def _finish_wallet_info(self, info) -> None:
        self._in_flight = False
        from .backpack_ui import WalletInfoOverlay

        self._close_all_overlays()
        self.show_wallet_info = True
        self.query_one(
            "#wallet_info", WalletInfoOverlay,
        ).update_from_info(info)
        self._render_all()

    def action_ledger_proof(self) -> None:
        """Proof the loaded save (F-ff0e4af0). Does not Rest, faucet, or settle."""
        if not self._engine or self._in_flight:
            return

        if not self._has_worker_runtime():
            self._ledger_proof_blocking()
            return

        self._in_flight = True
        self._close_all_overlays()
        self.show_ledger_proof = True
        from .backpack_ui import ProofOverlay

        self.query_one("#ledger_proof", ProofOverlay).update(
            "[b]Ledger Proof[/b]\n\nProving this save..."
        )
        self._render_all()
        self._ledger_proof_worker()

    def _ledger_proof_blocking(self):
        from .ledger_proof import proof_player_save

        result = proof_player_save(self._engine.state)
        self._finish_ledger_proof(result)
        return result

    @work(thread=True, exclusive=True, group="ledger", exit_on_error=False)
    def _ledger_proof_worker(self) -> None:
        from .ledger_proof import proof_player_save

        self._enter_worker()
        try:
            try:
                result = proof_player_save(self._engine.state)
            except Exception as exc:
                self._call_ui(self._worker_failed, "ledger proof", exc)
                return
            self._call_ui(self._finish_ledger_proof, result)
        finally:
            self._leave_worker()

    def _finish_ledger_proof(self, result) -> None:
        self._in_flight = False
        from .backpack_ui import ProofOverlay

        self._close_all_overlays()
        self.show_ledger_proof = True
        self.query_one(
            "#ledger_proof", ProofOverlay,
        ).update_from_proof(result.to_overlay_dict())
        self._render_all()

    def action_send_parcel(self) -> None:
        """Show the send parcel overlay with wallet + supply info."""
        if not self._engine:
            return

        bp = self._engine.state.backpack
        if not bp.enabled:
            self.notify("Enable backpack first (L → E)", markup=False)
            return

        from .backpack_models import XRPL_TOKEN_MAP
        from .backpack_ui import SendParcelOverlay

        supplies = self._engine.state.supplies
        supply_lines = [
            f"  {key}: {supplies.get(key)}"
            for key in sorted(XRPL_TOKEN_MAP.keys())
        ]

        self._close_all_overlays()
        self.show_send_parcel = True
        self.query_one(
            "#send_parcel", SendParcelOverlay,
        ).show_form("\n".join(supply_lines))
        self._render_all()

        # cli-tui-B-03: clear and focus the real input so the player can type
        # the parcel command. (No-op without a live DOM, e.g. unit tests.)
        try:
            inp = self.query_one("#parcel_input", Input)
            inp.value = ""
            inp.focus()
        except Exception:
            pass

    def on_input_submitted(self, event) -> None:
        """Parse + dispatch the send-parcel command (cli-tui-B-03).

        Honest replacement for the dead-end overlay: the player types
        '<address> <supply> <amount>' (or 'cancel'), we validate the address
        with the same shape check the CLI uses, then send + persist on a
        worker thread and report success/failure on the overlay.
        """
        if event.input.id != "parcel_input":
            return
        if not self.show_send_parcel or not self._engine:
            return

        raw = (event.value or "").strip()
        event.input.value = ""

        if not raw or raw.lower() == "cancel":
            self.show_send_parcel = False
            self._render_all()
            return

        from .backpack_ui import SendParcelOverlay

        overlay = self.query_one("#send_parcel", SendParcelOverlay)

        parts = raw.split()
        if len(parts) != 3:
            overlay.show_failure(
                "Expected: <address> <supply> <amount>  "
                "(e.g. rPT1Sjq... food 10)"
            )
            self._render_all()
            return

        address, supply, amount_str = parts
        try:
            amount = int(amount_str)
        except ValueError:
            overlay.show_failure(f"'{amount_str}' is not a whole number.")
            self._render_all()
            return
        if amount <= 0:
            overlay.show_failure("Amount must be a positive whole number.")
            self._render_all()
            return

        # Same address shape check the CLI uses (cli-tui-002), so a bad
        # address is caught before any testnet round-trip.
        from .cli import _is_valid_recipient

        if not _is_valid_recipient(address):
            overlay.show_failure(
                f"'{address}' is not a valid XRPL classic address "
                "(starts with 'r', 25-35 base58 chars)."
            )
            self._render_all()
            return

        supply_aliases = {
            "fod": "food",
            "wtr": "water",
            "watr": "water",
            "med": "meds",
            "amo": "ammo",
            "part": "parts",
            "prt": "parts",
        }
        supply = supply_aliases.get(supply.lower(), supply.lower())
        if self._in_flight:
            return
        if not self._has_worker_runtime():
            self._send_parcel_blocking(address, supply, amount)
            return
        self._in_flight = True
        overlay.update("[b]Send Parcel[/b]\n\nSending parcel...")
        self._render_all()
        self._send_parcel_worker(address, supply, amount)

    def _send_parcel_blocking(self, address: str, supply: str, amount: int):
        from .backpack import BackpackManager

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            result = mgr.send_parcel(self._engine.state, address, supply, amount)
        finally:
            mgr.close()
        if result.success:
            self._save()
        self._finish_send_parcel(result)
        return result

    @work(thread=True, exclusive=True, group="ledger", exit_on_error=False)
    def _send_parcel_worker(
        self, address: str, supply: str, amount: int,
    ) -> None:
        from .backpack import BackpackManager

        self._enter_worker()
        try:
            try:
                mgr = BackpackManager(persist=self._persist_hook())
                try:
                    result = mgr.send_parcel(self._engine.state, address, supply, amount)
                finally:
                    mgr.close()
                if result.success:
                    self._save()
            except Exception as exc:
                self._call_ui(self._worker_failed, "send parcel", exc)
                return
            self._call_ui(self._finish_send_parcel, result)
        finally:
            self._leave_worker()

    def _finish_send_parcel(self, result) -> None:
        self._in_flight = False
        from .backpack_ui import SendParcelOverlay

        overlay = self.query_one("#send_parcel", SendParcelOverlay)
        if result.success:
            overlay.show_success(result.message)
            self.notify("Parcel sent", markup=False)
        else:
            overlay.show_failure(result.message)
        self._sync_frame()
        self._render_all()

    def action_show_parcel(self, parcel) -> None:
        """Show a parcel notification for accept/refuse."""
        from .backpack_ui import ParcelNotification

        contents = ", ".join(
            f"{v} {k}" for k, v in parcel.contents.items()
        )
        self._close_all_overlays()
        self.show_parcel_notify = True
        self._current_parcel = parcel
        self.query_one(
            "#parcel_notify", ParcelNotification,
        ).show_parcel(parcel.sender, contents)
        self._render_all()

    def action_accept_parcel(self) -> None:
        """Accept the currently shown parcel."""
        # Serialize against any in-flight worker (accept mutates state +
        # _save()s synchronously) — see the worker-invariant note above.
        parcel = getattr(self, "_current_parcel", None)
        if not self._engine or self._in_flight or parcel is None:
            return

        from .backpack import BackpackManager, format_accepted_parcel

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            accepted = mgr.accept_parcel(parcel, self._engine.state)
        finally:
            mgr.close()
        if accepted:
            self._save()
            summary = format_accepted_parcel(parcel.contents)
            self.notify(f"Parcel accepted: {summary}", markup=False)
        else:
            self.notify("Parcel already handled", markup=False)
        self._current_parcel = None
        self._close_all_overlays()
        self._sync_frame()
        self._render_all()

    def action_refuse_parcel(self) -> None:
        """Refuse the currently shown parcel."""
        # Serialize against any in-flight worker (refuse mutates state +
        # _save()s synchronously) — see the worker-invariant note above.
        parcel = getattr(self, "_current_parcel", None)
        if not self._engine or self._in_flight or parcel is None:
            return

        from .backpack import BackpackManager

        mgr = BackpackManager(persist=self._persist_hook())
        try:
            refused = mgr.refuse_parcel(parcel)
        finally:
            mgr.close()
        if refused:
            self._save()
            self.notify("Parcel refused", markup=False)
        else:
            self.notify("Parcel already handled", markup=False)
        self._current_parcel = None
        self._close_all_overlays()
        self._render_all()

    def action_learn_more(self) -> None:
        """Show learn more overlay."""
        self._close_all_overlays()
        self.show_learn_more = True
        self._render_all()

    def action_nudge_dismiss(self) -> None:
        """Dismiss the nudge — never show again."""
        # Serialize against any in-flight worker: dismiss flips a flag and
        # _save()s synchronously — see the worker-invariant note above.
        if self._in_flight:
            return
        if self._engine:
            self._engine.state.backpack.nudge_dismissed = True
            self._save()
        self.show_nudge = False
        self._render_all()

    def action_close_overlay(self) -> None:
        """Close any open overlay."""
        self._close_all_overlays()
        self._render_all()

    def _close_all_overlays(self) -> None:
        """Close all overlays and drawers."""
        self.show_help = False
        self.show_journal = False
        self.show_ledger = False
        self.show_nudge = False
        self.show_enable_flow = False
        self.show_wallet_info = False
        self.show_learn_more = False
        self.show_send_parcel = False
        self.show_parcel_notify = False
        self.show_ledger_proof = False
        self._current_parcel = None

    def on_key(self, event) -> None:
        """Handle overlay keys and voice interrupt."""
        raw_key = event.key
        # Normalize single-character shifted/Caps-Lock keys to lowercase, except
        # explicit Shift+J ('J') which maps to the journal drawer.
        key = (
            raw_key
            if raw_key in ("J", "shift+j")
            else (raw_key.lower() if len(raw_key) == 1 else raw_key)
        )

        # On the end screen, 'c'/'C' copies the postcard to a file.
        # Handled first so it never collides with gameplay letters (the play
        # surface is behind the end screen and its keys are irrelevant now).
        if self.show_end:
            if key == "c":
                self.action_copy_postcard()
                event.prevent_default()
                return

        # cli-tui-B-02: while a step/ledger worker is running, swallow the
        # on_key-routed gameplay/overlay letters so queued keypresses can't
        # pile up and double-act. Escape (to close an overlay) still works.
        if self._in_flight and key != "escape":
            if not self._any_overlay_open() and key in ("e", "f", "g"):
                event.prevent_default()
                return

        # Escape closes any overlay (including help and journal drawer)
        if key == "escape":
            if self._any_overlay_open():
                self._close_all_overlays()
                self._render_all()
                event.prevent_default()
                return

        # Parcel notification keys
        if self.show_parcel_notify:
            if key == "a":
                self.action_accept_parcel()
                event.prevent_default()
                return
            if key == "r":
                self.action_refuse_parcel()
                event.prevent_default()
                return

        # Ledger menu keys (when menu is visible)
        if self.show_ledger:
            if key == "e":
                self.action_ledger_enable()
                event.prevent_default()
                return
            if key == "d":
                self.action_ledger_disable()
                event.prevent_default()
                return
            if key == "w":
                self.action_wallet_info()
                event.prevent_default()
                return
            if key == "p":
                self.action_send_parcel()
                event.prevent_default()
                return
            if key == "s":
                self.action_ledger_settle()
                event.prevent_default()
                return
            if key == "r":
                # Overlay-scoped: Binding r is CAMP REST. prevent_default
                # so the menu's "R) Proof this save" does not steal a rest.
                event.prevent_default()
                self.action_ledger_proof()
                return

        # Nudge keys
        if self.show_nudge:
            if key == "e":
                self.show_nudge = False
                self.action_ledger_enable()
                event.prevent_default()
                return
            if key == "n":
                self.action_nudge_dismiss()
                event.prevent_default()
                return

        # Learn more only when [L] Learn more is offered (nudge, or ledger menu
        # while backpack is OFF). When backpack is ON, L toggles ledger closed.
        bp_enabled = bool(
            self._engine and self._engine.state.backpack.enabled
        )
        if self.show_nudge or (self.show_ledger and not bp_enabled):
            if key == "l":
                self.action_learn_more()
                event.prevent_default()
                return

        # cli-tui-B-01: e/f/g pick the conditional escape valves when no
        # overlay is open. (5/6/7 are bound globally; the letters are routed
        # here so they don't collide with the ledger/nudge overlay letters.)
        if not self._any_overlay_open() and key in ("e", "f", "g"):
            self.action_choose(key.upper())
            event.prevent_default()
            return

        # Voice interrupt
        if self._voice_enabled and self._voice_bridge:
            self._voice_bridge.interrupt()


if __name__ == "__main__":
    LedgerTrailApp().run()
