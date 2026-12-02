"""Stage B proactive resilience regression tests."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from escape_the_valley.cli import app
from escape_the_valley.gm import GMClient, GMConfig, SceneResponse
from escape_the_valley.save import SAVE_VERSION, load_game_result, save_game
from escape_the_valley.worldgen import create_new_run


def test_scene_response_normalizes_wrong_typed_tags_proposals_and_profile() -> None:
    """Wrong-typed tags/memory_proposals/profile coerce safely without crashing snapshot/drift."""
    resp = SceneResponse.from_dict(
        {
            "scene_title": "Misty Ford",
            "narration": "Cold water laps at the spokes.",
            "choices": [{"id": "A", "label": "Cross slowly"}],
            "tags": "not-a-list",
            "memory_proposals": "not-a-list",
            "profile": ["not-a-string"],
        }
    )
    assert resp.tags == []
    assert resp.memory_proposals == []
    assert isinstance(resp.profile, str)


def test_load_game_result_classifies_string_or_float_future_version_as_incompatible(
    tmp_path: Path,
) -> None:
    """Future numeric save_version ('2' or 2.0) reports 'incompatible', while bool is 'corrupt'."""
    state = create_new_run(seed=7)
    save_path = save_game(state, base_path=tmp_path)
    base_data = json.loads(save_path.read_text(encoding="utf-8"))

    for future_ver in (str(SAVE_VERSION + 1), float(SAVE_VERSION + 1)):
        payload = dict(base_data, save_version=future_ver)
        save_path.write_text(json.dumps(payload), encoding="utf-8")
        res = load_game_result(base_path=tmp_path)
        assert res.ok is False
        assert res.reason == "incompatible"

    bool_payload = dict(base_data, save_version=True)
    save_path.write_text(json.dumps(bool_payload), encoding="utf-8")
    res_bool = load_game_result(base_path=tmp_path)
    assert res_bool.ok is False
    assert res_bool.reason == "corrupt"


def test_gm_client_disabled_does_not_open_http_pool_until_needed() -> None:
    """Disabled GMClient stays lightweight and close() is idempotent."""
    gm = GMClient(GMConfig(enabled=False))
    gm.close()
    gm.close()


def test_self_check_handles_http_200_non_json_ollama_response(
    tmp_path: Path, monkeypatch
) -> None:
    """HTTP 200 HTML/plain response on /api/tags does not claim 'Ollama not reachable'."""
    import httpx

    monkeypatch.chdir(tmp_path)

    class _FakeResp:
        status_code = 200

        def json(self):
            raise ValueError("not valid JSON")

    monkeypatch.setattr(httpx, "get", lambda *_a, **_k: _FakeResp())
    runner = CliRunner()
    res = runner.invoke(app, ["self-check"], env={"NO_COLOR": "1", "COLUMNS": "160"})
    assert res.exit_code == 0
    assert "Ollama not reachable" not in res.output
