"""A local tool counts as connected only when it really answers."""

import os
import sys
import time
from pathlib import Path

import pytest

from anyroute.harnesses.mcp_probe import answers, expand

REPLY = """
import json, sys
print("starting up", flush=True)
hello = json.loads(sys.stdin.readline())
print(json.dumps({"jsonrpc": "2.0", "method": "notice"}), flush=True)
print(json.dumps({"jsonrpc": "2.0", "id": hello["id"], KEY: {}}), flush=True)
sys.stdin.read()
"""


def _answers(folder: Path, code: str, seconds: float = 20.0) -> bool:
    command = (sys.executable, "-c", code)
    return answers(command, dict(os.environ), folder=folder, seconds=seconds)


def test_a_working_server_answers(tmp_path: Path) -> None:
    assert _answers(tmp_path, REPLY.replace("KEY", "'result'"))


@pytest.mark.parametrize(
    "code",
    [REPLY.replace("KEY", "'error'"), "raise SystemExit(1)", "print('hello')"],
)
def test_a_broken_server_does_not(tmp_path: Path, code: str) -> None:
    assert not _answers(tmp_path, code)


def test_a_missing_program_does_not(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing")
    assert not answers([missing], dict(os.environ), folder=tmp_path)


def test_a_silent_server_is_stopped_with_its_children(tmp_path: Path) -> None:
    child = (
        "import pathlib, time\n"
        "while True: pathlib.Path('alive').write_text(str(time.time())); "
        "time.sleep(0.1)"
    )
    parent = (
        "import subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, '-c', {child!r}])\n"
        "time.sleep(60)"
    )
    assert not _answers(tmp_path, parent, seconds=3.0)
    alive = tmp_path / "alive"
    time.sleep(0.5)
    before = alive.read_text()
    time.sleep(0.5)
    assert alive.read_text() == before


def test_settings_can_name_variables() -> None:
    environment = {"HOME": "/me"}
    assert expand("${HOME}/a ${NONE:-b}${NONE}", environment) == "/me/a b"
