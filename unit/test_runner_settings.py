"""The environment settings must reach pytest. Runs pytest in a subprocess, without a browser."""

import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from config import ROOT

_PROBE = """
import json, os
NAMES = ("tracing", "video", "screenshot", "reruns", "timeout", "timeout_method", "numprocesses", "headed")
def pytest_sessionstart(session):
    config = session.config
    if hasattr(config, "workerinput"):
        return
    with open(os.environ["PROBE_FILE"], "w") as file:
        json.dump({name: getattr(config.option, name) for name in NAMES}, file)
"""


def _options(tmp_path: Path, *args: str, **settings: str) -> dict[str, Any]:
    (tmp_path / "option_probe.py").write_text(_PROBE, encoding="utf-8")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    env = {
        **os.environ,
        "PYTHONPATH": str(tmp_path),
        "PYTEST_ADDOPTS": "",
        "PROBE_FILE": str(tmp_path / "options.json"),
        "BASE_URL": "",
        "DB_HOST": "",
        "DEMO_APP_PORT": str(port),
        "TRACE": "retain-on-failure",
        "VIDEO": "retain-on-failure",
        "RETRIES": "1",
        "WORKERS": "2",
        "TEST_TIMEOUT": "45000",
        "HEADLESS": "true",
        **settings,
    }
    command = [sys.executable, "-m", "pytest", "tests/api", "--collect-only", "-q", "-p", "option_probe"]
    command += ["--output", str(tmp_path / "results"), *args]
    completed = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    assert completed.returncode == 0, completed.stdout + completed.stderr
    loaded: dict[str, Any] = json.loads((tmp_path / "options.json").read_text(encoding="utf-8"))
    return loaded


def test_settings_reach_pytest(tmp_path: Path) -> None:
    assert _options(tmp_path) == {
        "tracing": "retain-on-failure",
        "video": "retain-on-failure",
        "screenshot": "only-on-failure",
        "reruns": 1,
        "timeout": 45,
        "timeout_method": "thread",
        "numprocesses": 2,
        "headed": False,
    }


def test_headless_false_opens_the_browser(tmp_path: Path) -> None:
    assert _options(tmp_path, HEADLESS="false")["headed"] is True


@pytest.mark.parametrize(
    ("flags", "name", "expected"),
    [
        (["--tracing", "off"], "tracing", "off"),
        (["--video=off"], "video", "off"),
        (["--screenshot", "off"], "screenshot", "off"),
        (["--reruns", "0"], "reruns", 0),
        (["--timeout", "5"], "timeout", 5),
        (["-n", "0"], "numprocesses", 0),
    ],
)
def test_a_command_line_flag_wins(tmp_path: Path, flags: list[str], name: str, expected: object) -> None:
    assert _options(tmp_path, *flags)[name] == expected
