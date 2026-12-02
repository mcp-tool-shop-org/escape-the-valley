"""npx launcher pin, syntax, and runtime contract tests (F-05786299 / F-b37ab27a)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BIN_JS = ROOT / "bin" / "escape-the-valley.js"
NODE_BIN = shutil.which("node")


def _package_json() -> dict:
    return json.loads((ROOT / "package.json").read_text(encoding="utf-8"))


def _package_version() -> str:
    return _package_json()["version"]


def _init_version() -> str:
    text = (ROOT / "src" / "escape_the_valley" / "__init__.py").read_text(
        encoding="utf-8"
    )
    match = re.search(r'__version__ = "([^"]+)"', text)
    assert match, "missing __version__"
    return match.group(1)


def _pyproject_version() -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'(?m)^version = "([^"]+)"', text)
    assert match, "missing pyproject version"
    return match.group(1)


def test_python_and_npm_versions_match():
    assert _package_version() == _init_version() == _pyproject_version()


def test_npx_launcher_pins_current_github_release():
    """Wrapper must not keep downloading a dead GitHub tag."""
    ver = _package_version()
    js = BIN_JS.read_text(encoding="utf-8")
    assert f'version: "{ver}"' in js
    assert f'tag: "v{ver}"' in js
    assert 'version: "1.1.1"' not in js


def test_package_json_bin_and_launcher_dependency():
    pkg = _package_json()
    assert pkg["bin"]["escape-the-valley"] == "bin/escape-the-valley.js"
    assert pkg["bin"]["trail"] == "bin/escape-the-valley.js"
    assert "@mcptoolshop/npm-launcher" in pkg["dependencies"]
    assert "bin/" in pkg["files"]


@pytest.mark.skipif(NODE_BIN is None, reason="node executable not on PATH")
def test_npx_launcher_js_syntax_check():
    proc = subprocess.run(
        [NODE_BIN, "--check", str(BIN_JS)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"node --check failed: {proc.stderr}"


@pytest.mark.skipif(NODE_BIN is None, reason="node executable not on PATH")
def test_npx_launcher_forwards_config_and_cli_args(tmp_path):
    """Execute bin/escape-the-valley.js against a stub @mcptoolshop/npm-launcher."""
    launcher_bin = (
        tmp_path
        / "node_modules"
        / "@mcptoolshop"
        / "npm-launcher"
        / "bin"
    )
    launcher_bin.mkdir(parents=True)
    (launcher_bin / "mcptoolshop-launch.js").write_text(
        '"use strict";\n'
        "const cfg = JSON.parse(process.env.MCPTOOLSHOP_LAUNCH_CONFIG || '{}');\n"
        "console.log(JSON.stringify({ cfg, argv: process.argv.slice(2) }));\n",
        encoding="utf-8",
    )

    env = dict(os.environ)
    env["NODE_PATH"] = str(tmp_path / "node_modules")
    env.pop("MCPTOOLSHOP_LAUNCH_CONFIG", None)

    proc = subprocess.run(
        [NODE_BIN, str(BIN_JS), "--help", "--seed", "42"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr!r}"
    payload = json.loads(proc.stdout.strip())
    ver = _package_version()
    assert payload["cfg"] == {
        "toolName": "escape-the-valley",
        "owner": "mcp-tool-shop-org",
        "repo": "escape-the-valley",
        "version": ver,
        "tag": f"v{ver}",
    }
    assert payload["argv"] == ["--help", "--seed", "42"]


@pytest.mark.skipif(NODE_BIN is None, reason="node executable not on PATH")
def test_npx_launcher_fails_closed_without_launcher_package(tmp_path):
    """When @mcptoolshop/npm-launcher is absent, wrapper exits non-zero."""
    env = dict(os.environ)
    env["NODE_PATH"] = str(tmp_path / "empty_modules")
    proc = subprocess.run(
        [NODE_BIN, str(BIN_JS), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        env=env,
        check=False,
    )
    assert proc.returncode != 0
    assert "MODULE_NOT_FOUND" in proc.stderr or "Cannot find module" in proc.stderr
