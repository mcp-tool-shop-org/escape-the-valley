"""Deterministic fuzz corpus & property regression suite run by pytest in CI.

Exercises every harness in ``fuzz/fuzz_trail_parsers_and_engine.py`` across
curated edge-case seeds and deterministic PRNG byte streams without requiring
native Linux Atheris wheels.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FUZZ_DIR = ROOT / "fuzz"
if str(FUZZ_DIR) not in sys.path:
    sys.path.insert(0, str(FUZZ_DIR))

import fuzz_common  # noqa: E402
from fuzz_trail_parsers_and_engine import (  # noqa: E402
    TestOneInput,
    check_camp_command_parser,
    check_event_loader,
    check_ledger_reconcile,
    check_save_and_secrets_loader,
    check_step_engine_invariants,
)

CURATED_CORPUS_SEEDS: tuple[bytes, ...] = (
    b"",
    b"\x00",
    b"\x01\xff\x00\xfe",
    b"\x00travel",
    b"\x01{\"save_version\": 999}",
    b"\x01\x01not-json-at-all\xff\xfe",
    b"\x01\x01[]",
    b"\x01\x01{\"save_version\": \"nan\"}",
    b"\x02\x01[{\"id\": \"bad\", \"choices\": \"not-a-list\"}]",
    b"\x02\x00\x04\x06" + b"event-seed-uncanny-overflow",
    b"\x03\x2a\x00\x08\x00\x01\x02\x03\x04\x05\x06\x07",
    b"\x04\x10\x00\x03\x00\x00\x00",
    b"\x04\x10\x00\x03\x01\x01\x01",
)


@pytest.mark.parametrize("seed_bytes", CURATED_CORPUS_SEEDS)
def test_curated_corpus_seeds(seed_bytes: bytes) -> None:
    """Every curated edge-case seed executes cleanly through TestOneInput."""
    TestOneInput(seed_bytes)


def test_deterministic_prng_camp_command_streams() -> None:
    rng = random.Random(20261208)
    for _ in range(120):
        payload = rng.randbytes(rng.randint(0, 64))
        check_camp_command_parser(payload)


def test_deterministic_prng_save_and_secrets_streams(tmp_path: Path) -> None:
    rng = random.Random(20261209)
    for idx in range(40):
        case_dir = tmp_path / f"case_{idx}"
        case_dir.mkdir()
        payload = rng.randbytes(rng.randint(1, 96))
        check_save_and_secrets_loader(payload, case_dir)


def test_deterministic_prng_event_loader_streams(tmp_path: Path) -> None:
    rng = random.Random(20261210)
    for idx in range(50):
        payload = rng.randbytes(rng.randint(1, 128))
        check_event_loader(payload, tmp_path / f"events_dir_{idx}")


def test_deterministic_prng_step_engine_streams() -> None:
    rng = random.Random(20261211)
    for _ in range(30):
        payload = rng.randbytes(rng.randint(4, 96))
        check_step_engine_invariants(payload)


def test_deterministic_prng_ledger_reconcile_streams() -> None:
    rng = random.Random(20261212)
    for _ in range(80):
        payload = rng.randbytes(rng.randint(2, 96))
        check_ledger_reconcile(payload)


def test_fuzz_common_provider_and_missing_atheris_exit(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    p = fuzz_common.Provider(b"\x05hello")
    assert p.remaining() == 6
    assert p.int_in_range(10, 10) == 10
    assert isinstance(p.rest_text(), str)
    assert p.remaining() == 0
    assert p.int_in_range(0, 5) == 0

    with fuzz_common.instrument(False):
        pass

    monkeypatch.setattr(fuzz_common, "atheris", None)
    rc = fuzz_common.main(TestOneInput)
    assert rc == 2
    assert "atheris is not installed" in capsys.readouterr().err


def test_main_entrypoint_smoke_hooks_and_corrupt_save_shapes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In-process entrypoint smoke hooks and structured corrupt-save shapes."""
    import json
    import runpy

    from escape_the_valley.save import (
        SAVE_DIR,
        SAVE_FILE,
        SECRETS_FILE,
        load_game_result,
        save_game,
    )
    from escape_the_valley.tui_app import LedgerTrailApp
    from escape_the_valley.worldgen import create_new_run

    monkeypatch.setenv("ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT", "1")
    monkeypatch.delenv("ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK", raising=False)
    runpy.run_module("escape_the_valley", run_name="__main__")
    count_out = capsys.readouterr().out.strip()
    assert int(count_out) >= 200

    monkeypatch.delenv("ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT", raising=False)
    monkeypatch.setenv("ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK", "1")
    runpy.run_module("escape_the_valley", run_name="__main__")
    assert "TUI_CHECK_OK" in capsys.readouterr().out

    orig_css = LedgerTrailApp.CSS_PATH
    bad_css = tmp_path / "broken.tcss"
    bad_css.write_text("Screen { invalid !!! ]]]", encoding="utf-8")
    monkeypatch.setattr(LedgerTrailApp, "CSS_PATH", str(bad_css))
    with pytest.raises(SystemExit) as exc_bad:
        runpy.run_module("escape_the_valley", run_name="__main__")
    assert exc_bad.value.code == 1
    assert "TUI_CHECK_FAILED" in capsys.readouterr().out

    empty_css = tmp_path / "empty.tcss"
    empty_css.write_text("/* only a comment */\n", encoding="utf-8")
    monkeypatch.setattr(LedgerTrailApp, "CSS_PATH", str(empty_css))
    with pytest.raises(SystemExit) as exc_empty:
        runpy.run_module("escape_the_valley", run_name="__main__")
    assert exc_empty.value.code == 1
    assert "zero rules" in capsys.readouterr().out
    monkeypatch.setattr(LedgerTrailApp, "CSS_PATH", orig_css)
    monkeypatch.delenv("ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK", raising=False)

    # Corrupt inner dict shapes and malformed secrets sidecars quarantine cleanly.
    base = tmp_path / "save_shapes"
    save_path = save_game(create_new_run(seed=77), base)
    valid_doc = json.loads(save_path.read_text(encoding="utf-8"))

    for mutation in (
        {"save_version": True},
        {"save_version": -1},
        {**valid_doc, "party": "not-a-dict"},
        {**valid_doc, "wagon": None},
        {**valid_doc, "supplies": ["bad"]},
        {**valid_doc, "map_nodes": "not-a-list"},
    ):
        case = tmp_path / f"mut_{id(mutation)}"
        tdir = case / SAVE_DIR
        tdir.mkdir(parents=True)
        (tdir / SAVE_FILE).write_text(json.dumps(mutation), encoding="utf-8")
        (tdir / SECRETS_FILE).write_text("[]", encoding="utf-8")
        res = load_game_result(case)
        assert not res.ok
        assert res.reason == "corrupt"

