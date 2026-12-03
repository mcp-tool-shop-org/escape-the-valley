"""Unit tests for scripts/smoke_test_binary.py (F-eaac37b2) and CLI/agent script fixes."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_script(rel_path: str, module_name: str):
    if module_name in sys.modules:
        return sys.modules[module_name]
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_SMOKE_MOD = _load_script("scripts/smoke_test_binary.py", "smoke_test_binary")
_NOTICES_MOD = _load_script("scripts/gen_third_party_notices.py", "gen_third_party_notices")
_PANEL_MOD = _load_script("scripts/sim_gm_panel.py", "sim_gm_panel")


class TestSmokeTestBinary:
    def test_sanitized_env_strips_hook_vars(self, monkeypatch):
        monkeypatch.setenv("ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT", "1")
        monkeypatch.setenv("ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK", "1")
        monkeypatch.setenv("KEEP_ME", "yes")

        env = _SMOKE_MOD.sanitized_env()
        assert "ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT" not in env
        assert "ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK" not in env
        assert env["KEEP_ME"] == "yes"

    def test_main_strips_inherited_smoke_hooks_from_all_checks(
        self, tmp_path, monkeypatch
    ):
        fake_bin = tmp_path / "escape-the-valley"
        fake_bin.write_text("stub", encoding="utf-8")

        monkeypatch.setenv("ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT", "1")
        monkeypatch.setenv("ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK", "1")

        recorded: list[tuple[tuple[str, ...], dict | None]] = []

        def fake_run(binary, *args, env=None):
            recorded.append((args, env))
            if args == ("--help",):
                return subprocess.CompletedProcess(
                    [binary, *args], 0, stdout="Usage: trail\n", stderr=""
                )
            if env and env.get("ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT") == "1":
                return subprocess.CompletedProcess(
                    [binary], 0, stdout="260\n", stderr=""
                )
            if env and env.get("ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK") == "1":
                return subprocess.CompletedProcess(
                    [binary], 0, stdout="TUI_CHECK_OK\n", stderr=""
                )
            if args == ("self-check",):
                return subprocess.CompletedProcess(
                    [binary, *args], 0, stdout="xrpl extra present\n", stderr=""
                )
            if args == ("licenses",):
                stdout = "\n".join([
                    "MIT License",
                    "Copyright (c) 2026 mcp-tool-shop",
                    "PYTHON SOFTWARE FOUNDATION LICENSE",
                    "xrpl-py",
                    "rich",
                    "textual",
                ])
                return subprocess.CompletedProcess(
                    [binary, *args], 0, stdout=stdout, stderr=""
                )
            raise AssertionError(f"unexpected call: args={args!r}")

        monkeypatch.setattr(_SMOKE_MOD, "_run", fake_run)
        monkeypatch.setattr(sys, "argv", ["smoke_test_binary.py", str(fake_bin)])

        rc = _SMOKE_MOD.main()
        assert rc == 0
        assert len(recorded) == 5

        # Checks 1 (--help), 4 (self-check), and 5 (licenses) must NOT see either hook.
        for idx in (0, 3, 4):
            env = recorded[idx][1]
            assert env is not None
            assert "ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT" not in env
            assert "ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK" not in env

        # Check 2 sets only EVENT_COUNT; check 3 sets only TUI_CHECK.
        assert "ESCAPE_THE_VALLEY_SMOKE_TUI_CHECK" not in recorded[1][1]
        assert "ESCAPE_THE_VALLEY_SMOKE_EVENT_COUNT" not in recorded[2][1]

    def test_main_usage_and_missing_binary(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["smoke_test_binary.py"])
        with pytest.raises(SystemExit) as exc:
            _SMOKE_MOD.main()
        assert exc.value.code == 2
        assert "usage:" in capsys.readouterr().err.lower()

        with pytest.raises(SystemExit) as exc_extra:
            _SMOKE_MOD.main(["a", "b"])
        assert exc_extra.value.code == 2

        monkeypatch.setattr(
            sys, "argv", ["smoke_test_binary.py", str(tmp_path / "missing")]
        )
        assert _SMOKE_MOD.main() == 1

    def test_main_help_exits_zero(self, capsys):
        with pytest.raises(SystemExit) as exc:
            _SMOKE_MOD.main(["--help"])
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "usage:" in out.lower()
        assert "binary" in out.lower()

    def test_run_passes_stdin_devnull(self, monkeypatch):
        captured: dict = {}

        def fake_subproc_run(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

        monkeypatch.setattr(_SMOKE_MOD.subprocess, "run", fake_subproc_run)
        proc = _SMOKE_MOD._run("/fake/bin", "--help", env={"A": "1"})
        assert proc.returncode == 0
        assert captured["kwargs"]["stdin"] is subprocess.DEVNULL

    def test_main_catches_timeout_and_oserror_cleanly(
        self, tmp_path, monkeypatch, capsys
    ):
        fake_bin = tmp_path / "escape-the-valley"
        fake_bin.write_text("stub", encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["smoke_test_binary.py", str(fake_bin)])

        def raise_timeout(*a, **k):
            raise subprocess.TimeoutExpired(
                cmd=[str(fake_bin), "--help"],
                timeout=60,
                output=b"partial out",
                stderr=b"partial err",
            )

        monkeypatch.setattr(_SMOKE_MOD.subprocess, "run", raise_timeout)
        assert _SMOKE_MOD.main() == 1
        err = capsys.readouterr().err
        assert "SMOKE TEST FAILED" in err
        assert "timed out" in err
        assert "partial err" in err

        def raise_oserror(*a, **k):
            raise OSError("Exec format error")

        monkeypatch.setattr(_SMOKE_MOD.subprocess, "run", raise_oserror)
        assert _SMOKE_MOD.main() == 1
        err2 = capsys.readouterr().err
        assert "SMOKE TEST FAILED" in err2
        assert "Exec format error" in err2


class TestGenThirdPartyNoticesArgparse:
    def test_help_does_not_create_file(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit) as exc:
            _NOTICES_MOD.main(["--help"])
        assert exc.value.code == 0
        assert not (tmp_path / "--help").exists()
        assert "usage:" in capsys.readouterr().out.lower()

    def test_trailing_target_without_value_exits_2(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit) as exc:
            _NOTICES_MOD.main(["--target"])
        assert exc.value.code == 2
        assert not (tmp_path / "--target").exists()
        assert capsys.readouterr().err

    def test_write_error_exits_1_with_stderr(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(
            _NOTICES_MOD,
            "write_third_party_notices",
            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")),
        )
        rc = _NOTICES_MOD.main([str(tmp_path / "OUT.txt")])
        assert rc == 1
        assert "NOTICES GENERATION FAILED: disk full" in capsys.readouterr().err


class TestSimGmPanelSafetyAndStream:
    def test_default_models_are_local_only(self):
        assert ":cloud" not in _PANEL_MOD._DEFAULT_MODELS.lower()
        assert "-cloud" not in _PANEL_MOD._DEFAULT_MODELS.lower()

    @pytest.mark.parametrize(
        "bad_models,host",
        [
            ("hermes3:8b,glm-4.6:cloud", "http://localhost:11434"),
            ("deepseek-v3-cloud", "http://localhost:11434"),
            ("hermes3:8b", "https://ollama.com"),
            ("hermes3:8b", "https://remote.example:11434"),
        ],
    )
    def test_rejects_cloud_models_and_hosts(self, bad_models, host, capsys):
        rc = _PANEL_MOD.main(["--models", bad_models, "--host", host])
        assert rc == 2
        assert "disallowed" in capsys.readouterr().err

    def test_timed_gm_wires_on_token_when_stream_enabled(self):
        class FakeGM:
            def __init__(self):
                self.seen_on_token = []

            def generate_scene(self, *a, on_token=None, **k):
                self.seen_on_token.append(("scene", on_token))
                if on_token is not None:
                    on_token("chunk")
                return None

            def generate_outcome(self, *a, on_token=None, **k):
                self.seen_on_token.append(("outcome", on_token))
                return None

            def generate_epilogue(self, *a, **k):
                return ""

        gm = FakeGM()
        timed = _PANEL_MOD._TimedGM(gm, stream=True)
        gm.generate_scene()
        gm.generate_outcome()
        assert gm.seen_on_token[0][1] is not None
        assert gm.seen_on_token[1][1] is not None
        assert timed.stream_chunks == 1

        gm_no_stream = FakeGM()
        _PANEL_MOD._TimedGM(gm_no_stream, stream=False)
        gm_no_stream.generate_scene()
        assert gm_no_stream.seen_on_token[0][1] is None

    def test_model_agg_separates_epilogue_from_scene_outcome_attempts(self):
        r = _PANEL_MOD.RunResult(
            model="hermes3:8b",
            seed=1,
            profile="fireside",
            weirdness=2,
            days=10,
            survivors=2,
            party_size=4,
            distance=100,
            ending_tier="weathered",
            cause="victory",
            gm_calls=10,
            gm_stats_delta={"attempts": 10, "successes": 9},
            epilogue_stats_delta={"attempts": 1, "successes": 1},
            mean_latency_s=1.0,
            max_latency_s=2.0,
            bricked=False,
            timed_out=False,
        )
        agg = _PANEL_MOD.ModelAgg(model="hermes3:8b")
        agg.add(r)
        assert agg.gm_calls == 10
        assert agg.attempts == 10
        assert agg.successes == 9
        assert agg.epilogue_attempts == 1
        assert agg.epilogue_successes == 1


class TestSimScriptsValidation:
    def test_sim_skilled_and_simulate_reject_nonpositive_runs(self, capsys):
        sim_skilled = _load_script("scripts/sim_skilled.py", "sim_skilled")
        simulate = _load_script("scripts/simulate.py", "simulate")
        assert sim_skilled.main(["0"]) == 2
        assert "num_runs must be >= 1" in capsys.readouterr().err
        assert simulate.main(["-3"]) == 2
        assert "num_runs must be >= 1" in capsys.readouterr().err

    def test_sim_scripts_help_and_extra_args(self, capsys):
        sim_skilled = _load_script("scripts/sim_skilled.py", "sim_skilled")
        simulate = _load_script("scripts/simulate.py", "simulate")
        for mod in (simulate, sim_skilled):
            with pytest.raises(SystemExit) as exc_help:
                mod.main(["--help"])
            assert exc_help.value.code == 0
            assert "num_runs" in capsys.readouterr().out

            with pytest.raises(SystemExit) as exc_extra:
                mod.main(["5", "extra"])
            assert exc_extra.value.code == 2
            assert capsys.readouterr().err

    def test_ledger_proof_cli_validation_and_stderr(self, monkeypatch, capsys):
        ledger_mod = _load_script("scripts/ledger_proof.py", "ledger_proof_script")

        with pytest.raises(SystemExit) as exc_help:
            ledger_mod.main(["--help"])
        assert exc_help.value.code == 0
        assert "--max-steps" in capsys.readouterr().out

        assert ledger_mod.main(["--max-steps", "0"]) == 2
        assert "--max-steps must be >= 1" in capsys.readouterr().err

        def fake_run_proof(seed, max_steps=600, on_progress=None):
            if on_progress is not None:
                from escape_the_valley.worldgen import create_new_run

                on_progress(create_new_run(seed=seed))
            raise RuntimeError("faucet offline")

        monkeypatch.setattr(ledger_mod, "run_proof", fake_run_proof)
        assert ledger_mod.main(["--seed", "42"]) == 2
        captured = capsys.readouterr()
        assert "[ERROR] faucet offline" in captured.err
        assert "[ERROR]" not in captured.out

    def test_yaml_to_json_help_exits_zero(self, capsys):
        yaml_mod = _load_script("scripts/yaml_to_json.py", "yaml_to_json")
        with pytest.raises(SystemExit) as exc:
            yaml_mod.main(["--help"])
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "event_skeletons.json" in out

    @pytest.mark.parametrize(
        "argv,flag",
        [
            (["--runs", "0", "--no-crosscheck"], "--runs"),
            (["--max-steps", "0", "--no-crosscheck"], "--max-steps"),
            (["--gm-timeout", "0", "--no-crosscheck"], "--gm-timeout"),
            (["--per-run-timeout-sec", "-1", "--no-crosscheck"], "--per-run-timeout-sec"),
            (["--gm-timeout", "nan", "--no-crosscheck"], "--gm-timeout"),
        ],
    )
    def test_sim_gm_panel_rejects_invalid_numeric_bounds(self, argv, flag, capsys):
        assert _PANEL_MOD.main(argv) == 2
        assert flag in capsys.readouterr().err

    def test_headless_sim_scripts_do_not_autosave_to_cwd(self, tmp_path, monkeypatch):
        from escape_the_valley.models import GMProfile

        monkeypatch.chdir(tmp_path)
        sim_skilled = _load_script("scripts/sim_skilled.py", "sim_skilled")
        simulate = _load_script("scripts/simulate.py", "simulate")

        simulate.simulate_run(42, max_steps=5)
        assert not (tmp_path / ".trail").exists()

        sim_skilled.simulate_run(42, max_steps=5)
        assert not (tmp_path / ".trail").exists()

        # Keep _run_one offline (zero Ollama/network calls) while exercising real StepEngine.
        monkeypatch.setattr(_PANEL_MOD.GMClient, "generate_scene", lambda *a, **k: None)
        monkeypatch.setattr(_PANEL_MOD.GMClient, "generate_outcome", lambda *a, **k: None)
        monkeypatch.setattr(_PANEL_MOD.GMClient, "generate_epilogue", lambda *a, **k: "")
        res = _PANEL_MOD._run_one(
            model="hermes3:8b",
            seed=42,
            profile=GMProfile.FIRESIDE,
            weirdness=2,
            max_steps=5,
            host="http://127.0.0.1:1",
            gm_timeout=1.0,
            per_run_timeout_s=10.0,
            stream=False,
        )
        assert res.bricked is False
        assert not (tmp_path / ".trail").exists()


class TestSkilledBotIsolation:
    def test_independent_engines_do_not_leak_step_counter(self):
        from agents.skilled import choose_intent, reset_step_counter
        from escape_the_valley.gm import GMConfig
        from escape_the_valley.intent import GamePhase, IntentAction
        from escape_the_valley.step_engine import StepEngine
        from escape_the_valley.worldgen import create_new_run

        reset_step_counter()
        s1 = create_new_run(seed=42)
        s2 = create_new_run(seed=42)
        s1.wagon.condition = 20
        s2.wagon.condition = 20
        e1 = StepEngine(s1, GMConfig(enabled=False), autosave=False)
        e2 = StepEngine(s2, GMConfig(enabled=False), autosave=False)

        # Ensure CAMP phase for deterministic pace-counter check.
        assert e1.phase == GamePhase.CAMP
        assert e2.phase == GamePhase.CAMP

        # Advance e1 7 times without calling reset_step_counter().
        for _ in range(7):
            intent = choose_intent(s1, e1)
            assert intent.action != IntentAction.CHANGE_PACE

        # e2 starts at step 1, NOT step 8 — no cross-run counter leak.
        e2_first = choose_intent(s2, e2)
        assert e2_first.action != IntentAction.CHANGE_PACE

        # e1's 8th call hits the pace check and requests slow pace.
        e1_eighth = choose_intent(s1, e1)
        assert e1_eighth.action == IntentAction.CHANGE_PACE
        assert e1_eighth.pace == "slow"
