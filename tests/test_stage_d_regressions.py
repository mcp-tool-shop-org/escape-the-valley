"""Stage D visual, TUI compositor, CLI status, and site brand-harmony regression tests."""

from __future__ import annotations

import asyncio
from io import StringIO
from pathlib import Path

from rich.console import Console

from escape_the_valley import ui
from escape_the_valley.adapter import state_to_frame
from escape_the_valley.gm import GMConfig
from escape_the_valley.step_engine import StepEngine
from escape_the_valley.tui_app import LedgerTrailApp
from escape_the_valley.worldgen import create_new_run

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_tui_hud_visible_without_overlay_mask_or_footer_overlap() -> None:
    """80x24 launch keeps #overlays hidden, full 80-col width, and EventBar above Footer."""

    async def _run() -> None:
        eng = StepEngine(create_new_run(seed=42), GMConfig(enabled=False), autosave=False)
        tui_app = LedgerTrailApp(engine=eng)
        async with tui_app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            overlays = tui_app.query_one("#overlays")
            main_grid = tui_app.query_one("#main")
            eventbar = tui_app.query_one("#eventbar")
            footer = tui_app.query_one("Footer")

            assert overlays.display is False
            assert tui_app.screen.max_scroll_y == 0
            assert main_grid.region.width == 80
            assert eventbar.display is True
            assert eventbar.region.bottom <= footer.region.y

            await pilot.press("question_mark")
            await pilot.pause()
            assert overlays.display is True
            assert overlays.styles.visibility == "hidden"
            assert tui_app.query_one("#help").display is True
            assert tui_app.query_one("#help").styles.visibility == "visible"

            await pilot.press("escape")
            await pilot.pause()
            assert overlays.display is False

    asyncio.run(_run())


def test_tui_end_screen_hides_eventbar_and_deduplicates_headline() -> None:
    """Game-over EndScreen hides #eventbar and prints ending_headline only once."""

    async def _run() -> None:
        state = create_new_run(seed=11)
        state.game_over = True
        state.victory = True
        eng = StepEngine(state, GMConfig(enabled=False), autosave=False)
        tui_app = LedgerTrailApp(engine=eng)
        async with tui_app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            end_screen = tui_app.query_one("#end_screen")
            eventbar = tui_app.query_one("#eventbar")
            assert tui_app.query_one("#overlays").display is True
            assert end_screen.display is True
            assert eventbar.display is False

            snap = state_to_frame(eng)
            assert snap.ending_headline
            assert str(end_screen.content).count(snap.ending_headline) == 1

    asyncio.run(_run())


def test_cli_show_status_wagon_cue_and_light_terminal_safety(monkeypatch) -> None:
    """CLI show_status includes monochrome wagon cue and avoids hardcoded white text."""
    state = create_new_run(seed=21)
    state.wagon.condition = 15
    for width in (80, 72, 60):
        buf = StringIO()
        test_console = Console(file=buf, width=width, no_color=True, force_terminal=False)
        monkeypatch.setattr(ui, "console", test_console)
        ui.show_status(state)
        rendered = buf.getvalue()
        assert "(CRITICAL)" in rendered
        assert ",," not in rendered
        assert "…" not in rendered

    ui_source = (REPO_ROOT / "src" / "escape_the_valley" / "ui.py").read_text(encoding="utf-8")
    assert 'style="white"' not in ui_source
    assert 'style="bold white"' not in ui_source


def test_site_favicon_and_starlight_theme_harmony() -> None:
    """Site ships SVG favicon, links it in Astro + landing HTML, and themes light + dark."""
    favicon = REPO_ROOT / "site" / "public" / "favicon.svg"
    astro_cfg = (REPO_ROOT / "site" / "astro.config.mjs").read_text(encoding="utf-8")
    landing = (REPO_ROOT / "site" / "public" / "index.html").read_text(encoding="utf-8")
    starlight_css = (
        REPO_ROOT / "site" / "src" / "styles" / "starlight-custom.css"
    ).read_text(encoding="utf-8")

    assert favicon.is_file()
    assert favicon.read_text(encoding="utf-8").lstrip().startswith("<svg")
    assert "favicon: '/favicon.svg'" in astro_cfg
    assert "items: [{ autogenerate: { directory: 'handbook' } }]" in astro_cfg
    assert '/escape-the-valley/favicon.svg' in landing
    assert ":root[data-theme='light']" in starlight_css
    assert ":root[data-theme='dark']" in starlight_css
    assert "#fbf7ee" in starlight_css
    assert "#0b0a09" in starlight_css
