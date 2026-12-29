"""Check that a local MCP server starts and answers, without Claude Code."""

import json
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
from collections.abc import Mapping, Sequence
from contextlib import suppress
from pathlib import Path
from typing import IO

from anyroute.core.json_types import JsonObject, load_json_value

_VARIABLE = re.compile(r"\$\{(\w+)(?::-([^}]*))?\}")
_HELLO: JsonObject = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "anyroute", "version": "1"},
    },
}


def expand(text: str, environment: Mapping[str, str]) -> str:
    """Fill in ${NAME} and ${NAME:-default} the way Claude Code does."""

    def value(match: re.Match[str]) -> str:
        return environment.get(match[1]) or match[2] or ""

    return _VARIABLE.sub(value, text)


def answers(
    command: Sequence[str],
    environment: Mapping[str, str],
    *,
    folder: Path,
    seconds: float = 60.0,
) -> bool:
    """Start the server, say hello, and stop it again."""
    program = shutil.which(command[0], path=environment.get("PATH")) or command[0]
    try:
        process = subprocess.Popen(
            [program, *command[1:]],
            cwd=folder,
            env=dict(environment),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name != "nt",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except OSError:
        return False
    reader: threading.Thread | None = None
    try:
        if process.stdin is None or process.stdout is None:
            return False
        lines: queue.SimpleQueue[bytes | None] = queue.SimpleQueue()
        # Daemon: a grandchild may keep the pipe open after the server stops.
        reader = threading.Thread(
            target=_read_lines, args=(process.stdout, lines), daemon=True
        )
        reader.start()
        with suppress(OSError):
            process.stdin.write(json.dumps(_HELLO).encode() + b"\n")
            process.stdin.flush()
        return _wait_for_hello(lines, time.monotonic() + seconds)
    finally:
        _stop(process)
        if reader is not None:
            reader.join(timeout=2)


def _read_lines(stream: IO[bytes], lines: queue.SimpleQueue[bytes | None]) -> None:
    with suppress(OSError, ValueError), stream:
        for line in stream:
            lines.put(line)
    lines.put(None)


def _wait_for_hello(lines: queue.SimpleQueue[bytes | None], deadline: float) -> bool:
    while (left := deadline - time.monotonic()) > 0:
        try:
            line = lines.get(timeout=left)
        except queue.Empty:
            return False
        if line is None:
            return False
        try:
            message = load_json_value(line)
        except ValueError:
            continue
        if isinstance(message, dict) and message.get("id") == 1:
            return "result" in message
    return False


def _stop(process: subprocess.Popen[bytes]) -> None:
    # A server ends by itself when its input closes; launchers such as uvx start
    # it as a child, so stop the whole group if it stays.
    if process.stdin is not None:
        with suppress(OSError):
            process.stdin.close()
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=3)
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    else:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=5)
