"""Stage D script encoding, persistence, and summary formatting regression tests."""

from __future__ import annotations

import importlib.util
import io
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from escape_the_valley.backpack_models import SettlementRecord
from escape_the_valley.ledger_proof import reconcile

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_script(rel_path: str, module_name: str):
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sample_report():
    minted = {"food": 50, "water": 50, "meds": 10, "ammo": 20, "parts": 10}
    settlements = [
        SettlementRecord(
            day=5,
            location="Town A",
            deltas={"food": -10},
            txids=["AAA111"],
            status="settled",
            memo="TRAIL|RUN:stageD|DAY:5",
        )
    ]
    settled = {"food": 40, "water": 50, "meds": 10, "ammo": 20, "parts": 10}
    ledger = {"FOD": 40, "WTR": 50, "MED": 10, "AMO": 20, "PRT": 10}
    return reconcile(
        run_id="stageD",
        seed=1015,
        minted_initial=minted,
        ledger_balances=ledger,
        last_settled_supplies=settled,
        settlements=settlements,
        pending=[],
        player_address="rPlayer",
        issuer_address="rIssuer",
    )


def _sub_env(encoding: str) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = encoding
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return env


@pytest.mark.parametrize("encoding", ["cp1252", "cp437"])
def test_ledger_proof_help_survives_legacy_console_encodings(encoding: str) -> None:
    """`scripts/ledger_proof.py --help` exits 0 under cp1252 and cp437."""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "ledger_proof.py"), "--help"],
        cwd=str(REPO_ROOT),
        env=_sub_env(encoding),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding=encoding,
        errors="replace",
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    assert "--seed" in proc.stdout
    assert "known-winning run" in proc.stdout


@pytest.mark.parametrize("encoding", ["cp1252", "cp437"])
def test_ledger_proof_main_persists_and_survives_console_encodings(
    tmp_path: Path, encoding: str
) -> None:
    """Offline mocked `ledger_proof.main()` succeeds and writes .json/.md under cp1252/cp437."""
    out_dir = tmp_path / "proofs"
    driver = tmp_path / "run_ledger_proof_mocked.py"
    driver.write_text(
        f"""from __future__ import annotations
import importlib.util
import sys
from pathlib import Path

repo = Path({str(REPO_ROOT)!r})
sys.path.insert(0, str(repo / "src"))

from escape_the_valley.backpack_models import SettlementRecord
from escape_the_valley.ledger_proof import reconcile

spec = importlib.util.spec_from_file_location(
    "ledger_proof_script", repo / "scripts" / "ledger_proof.py"
)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)

def fake_run_proof(seed: int, max_steps: int = 600, on_progress=None):
    return reconcile(
        run_id="stageD",
        seed=seed,
        minted_initial={{"food": 50, "water": 50, "meds": 10, "ammo": 20, "parts": 10}},
        ledger_balances={{"FOD": 40, "WTR": 50, "MED": 10, "AMO": 20, "PRT": 10}},
        last_settled_supplies={{"food": 40, "water": 50, "meds": 10, "ammo": 20, "parts": 10}},
        settlements=[
            SettlementRecord(
                day=5,
                location="Town A",
                deltas={{"food": -10}},
                txids=["AAA111"],
                status="settled",
                memo="TRAIL|RUN:stageD|DAY:5",
            )
        ],
        pending=[],
        player_address="rPlayer",
        issuer_address="rIssuer",
    )

mod.run_proof = fake_run_proof
raise SystemExit(mod.main(["--out", {str(out_dir)!r}]))
""",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(driver)],
        cwd=str(REPO_ROOT),
        env=_sub_env(encoding),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr.decode(encoding, errors="replace")
    assert (out_dir / "ledger_proof_stageD.json").is_file()
    assert (out_dir / "ledger_proof_stageD.md").is_file()


def test_ledger_proof_writes_reports_before_printing_markdown_and_handles_no_reconfigure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reports are saved before printing markdown, and streams without reconfigure do not crash."""
    mod = _load_script("scripts/ledger_proof.py", "ledger_proof_stage_d")
    report = _sample_report()
    monkeypatch.setattr(mod, "run_proof", lambda *a, **k: report)

    fake_out = io.StringIO()
    fake_err = io.StringIO()
    assert not hasattr(fake_out, "reconfigure")
    monkeypatch.setattr(sys, "stdout", fake_out)
    monkeypatch.setattr(sys, "stderr", fake_err)

    out_dir = tmp_path / "proofs"
    orig_print = print

    def fail_on_markdown(*args, **kwargs):
        text = " ".join(str(a) for a in args)
        if "Ledger Reconciliation Proof" in text or "\u03a3" in text:
            assert (out_dir / "ledger_proof_stageD.json").is_file()
            assert (out_dir / "ledger_proof_stageD.md").is_file()
            raise UnicodeEncodeError("charmap", text, 0, 1, "simulated console failure")
        orig_print(*args, **kwargs)

    monkeypatch.setattr("builtins.print", fail_on_markdown)
    with pytest.raises(UnicodeEncodeError):
        mod.main(["--out", str(out_dir)])

    assert (out_dir / "ledger_proof_stageD.json").is_file()
    assert (out_dir / "ledger_proof_stageD.md").is_file()


def test_sim_gm_panel_help_survives_cp437() -> None:
    """`scripts/sim_gm_panel.py --help` exits 0 under PYTHONIOENCODING=cp437."""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "sim_gm_panel.py"), "--help"],
        cwd=str(REPO_ROOT),
        env=_sub_env("cp437"),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="cp437",
        errors="replace",
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Cross-family GM panel simulator --" in proc.stdout


def test_sim_skilled_and_simulate_table_formatting_and_zero_deaths() -> None:
    """`sim_skilled.py 2` and `simulate.py 2` align progress to 2 decimals and match dividers."""
    skilled = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "sim_skilled.py"), "2"],
        cwd=str(REPO_ROOT),
        env=_sub_env("utf-8"),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=20,
    )
    # 2 runs hits 100% win rate outside the 20-40% acceptance band, so exit 1 is expected.
    assert skilled.returncode in (0, 1), skilled.stderr
    assert "-" * 78 in skilled.stdout
    assert "-" * 79 not in skilled.stdout
    if "No deaths!" in skilled.stdout:
        assert "Death causes:" not in skilled.stdout
    assert re.search(r"\b2000\s+\d+\s+\d+\.\d{2}\b", skilled.stdout)
    assert re.search(r"\b2001\s+\d+\s+\d+\.\d{2}\b", skilled.stdout)

    sim = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "simulate.py"), "2"],
        cwd=str(REPO_ROOT),
        env=_sub_env("utf-8"),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert sim.returncode == 0, sim.stderr
    assert "-" * 74 in sim.stdout
    assert "-" * 75 not in sim.stdout
    assert re.search(r"\b1000\s+\d+\s+\d+\.\d{2}\b", sim.stdout)
    assert re.search(r"\b1001\s+\d+\s+\d+\.\d{2}\b", sim.stdout)


def test_sim_skilled_guards_death_causes_header_on_zero_and_nonzero_deaths(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Zero-death runs omit `Death causes:`, while runs with deaths still display it."""
    mod = _load_script("scripts/sim_skilled.py", "sim_skilled_stage_d")

    def _row(seed: int, victory: bool, progress: float) -> dict:
        return {
            "seed": seed,
            "day": 40,
            "victory": victory,
            "cause": "victory" if victory else "starvation",
            "progress": progress,
            "food": 10,
            "water": 10,
            "wagon": 80,
            "alive": 2 if victory else 0,
            "doctrine": "no_debts",
            "breakdowns": 1,
            "events_total": 10,
            "events_high_sev": 1,
            "maintenance_windows": 2,
            "caches_found": 1,
            "escape_valves": 0,
            "hunts": 3,
        }

    monkeypatch.setattr(mod, "simulate_run", lambda seed: _row(seed, True, 1.0))
    mod.main(["2"])
    zero_out = capsys.readouterr().out
    assert "No deaths!" in zero_out
    assert "Death causes:" not in zero_out
    assert " 1.00 " in zero_out

    monkeypatch.setattr(
        mod,
        "simulate_run",
        lambda seed: _row(seed, seed == 2000, 1.0 if seed == 2000 else 0.5),
    )
    mod.main(["2"])
    death_out = capsys.readouterr().out
    assert "Death causes:" in death_out
    assert " 0.50 " in death_out
    assert " 1.00 " in death_out
