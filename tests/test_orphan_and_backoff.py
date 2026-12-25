"""A helper's CLI doesn't outlive a session the app gave up on, and a crashing gateway is restarted ever more
slowly."""
import os
import subprocess
import sys
import types

import pytest

from decompnet.app import mcp_gateway
from decompnet.app.agents import Manager


def _session():
    said = []
    return types.SimpleNamespace(proc=None, agent_name="helper", push=lambda kind, text: said.append(text), said=said)


def _manager(cli_session):
    manager = Manager.__new__(Manager)
    manager.net = types.SimpleNamespace()
    manager._cli_session = cli_session
    return manager


def _sleeper():
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)


@pytest.mark.skipif(os.name == "nt", reason="process groups")
def test_a_session_that_raises_ends_its_cli():
    s, started = _session(), []

    def session(self_s, token, workdir):
        self_s.proc = _sleeper()
        started.append(self_s.proc)
        raise KeyError("bad output line")

    manager = _manager(session)
    try:
        with pytest.raises(KeyError):
            manager._run_cli(s, "token", None)
        assert started[0].poll() is not None and s.proc is None
        assert any("failed while following" in text for text in s.said)
    finally:
        for proc in started:
            proc.kill()


def test_a_session_that_ended_is_left_alone():
    s = _session()
    manager = _manager(lambda *a: True)
    assert manager._run_cli(s, "token", None) is True
    assert s.said == []


class _Stopping:
    """`Gateway.stopping` that records each pause instead of sleeping, and stops after `limit` of them."""

    def __init__(self, limit):
        self.pauses, self.limit = [], limit

    def wait(self, pause):
        self.pauses.append(pause)
        return self.is_set()

    def is_set(self):
        return len(self.pauses) > self.limit


def _watch(monkeypatch, lifetimes, launch=None, pauses=None):
    """Run the watcher over gateways that each live `lifetimes[i]` seconds; return the pauses it took."""
    clock = [1000.0]
    monkeypatch.setattr(mcp_gateway.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(mcp_gateway.error_reports, "rust_stopped", lambda *a: None)
    gateway = mcp_gateway.Gateway(mcp_gateway.Path("gateway"), "http://127.0.0.1:1/mcp")
    gateway.stopping = _Stopping(pauses or len(lifetimes))
    lives = list(lifetimes)

    def process():
        def wait():
            if not lives:
                gateway.stopping.limit = -1  # no more to watch
                gateway.stopping.pauses.append(None)
                return 0
            clock[0] += lives.pop(0)
            return 1
        return types.SimpleNamespace(wait=wait)

    def start(port):
        if launch is not None:
            launch()
        gateway.process, gateway.launched_at = process(), clock[0]

    gateway._launch = start
    gateway.process, gateway.launched_at = process(), clock[0]
    gateway._watch()
    return [p for p in gateway.stopping.pauses if p is not None]


def test_a_gateway_that_keeps_crashing_waits_longer_each_time(monkeypatch):
    assert _watch(monkeypatch, [1.0] * 9) == [0.5, 1, 2, 4, 8, 16, 30, 30, 30]


def test_one_that_served_a_while_is_restarted_at_once(monkeypatch):
    assert _watch(monkeypatch, [1.0, 1.0, 1.0, 3600.0, 1.0]) == [0.5, 1, 2, 0.5, 1]


def test_failed_starts_back_off_too(monkeypatch):
    failures = [OSError("port taken")] * 3

    def launch():
        if failures:
            raise failures.pop()

    assert _watch(monkeypatch, [3600.0], launch, pauses=4) == [0.5, 1, 2, 4]
