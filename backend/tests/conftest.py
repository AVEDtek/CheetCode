import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent

sys.path.insert(0, str(TESTS_DIR))

from support.client import Client  # noqa: E402
from support.runner_service import unused_url as _unused_url  # noqa: E402


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _launch_server(tmp_path_factory, **seconds):
    """Run `python -m cheetcode`; keyword args override phase lengths, e.g. TURN=1."""
    port = _free_port()
    env = {**os.environ, "HOST": "127.0.0.1", "PORT": str(port)}
    env.update({f"CHEETCODE_{phase}_SECONDS": str(value) for phase, value in seconds.items()})
    log = open(tmp_path_factory.mktemp("server") / "server.log", "w")  # noqa: SIM115 - closed in _stop_server
    proc = subprocess.Popen(
        [sys.executable, "-m", "cheetcode"],
        cwd=BACKEND_DIR, env=env, stdout=log, stderr=subprocess.STDOUT,
    )

    deadline = time.monotonic() + 10
    while True:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            if proc.poll() is not None or time.monotonic() > deadline:
                proc.kill()
                raise RuntimeError(f"server failed to start; see {log.name}") from None
            time.sleep(0.05)
    return proc, log, f"ws://127.0.0.1:{port}"


def _stop_server(proc, log):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    log.close()


@pytest.fixture
def unused_url():
    """A URL nothing listens on: a runner service that is down."""
    return _unused_url()


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    """The server with its production phase durations."""
    proc, log, url = _launch_server(tmp_path_factory)
    yield url
    _stop_server(proc, log)


@pytest.fixture(scope="session")
def fast_server(tmp_path_factory):
    """The server with phases shortened to seconds, for timer-driven behavior."""
    proc, log, url = _launch_server(
        tmp_path_factory, BRIEFING=2, TURN=1, CODING=3, VOTING=2
    )
    yield url
    _stop_server(proc, log)


@pytest.fixture
async def connect():
    """Factory for connected clients; closes them all at teardown."""
    clients = []

    async def _connect(url, name=None):
        client = await Client.connect(url, name)
        clients.append(client)
        return client

    yield _connect
    for client in clients:
        await client.close()
