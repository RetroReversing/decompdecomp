"""The gateway's database writes are the app's alone, and joining a room is limited."""
import os
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest
from starlette.requests import Request
from starlette.testclient import TestClient

from decompnet.app import collab, mcp_gateway
from decompnet.app.cross_fanout import Fanout


def test_the_secret_is_private_and_sent_from_beside_the_port(tmp_path):
    secret = tmp_path / mcp_gateway.WRITE_SECRET_FILE
    secret.write_text("old")
    secret.chmod(0o644)
    mcp_gateway._write_private(secret, "s3cret")
    if os.name != "nt":
        assert secret.stat().st_mode & 0o777 == 0o600
    (tmp_path / "mcp-gateway.port").write_text("1")
    store = tmp_path / "project-databases" / "1.sqlite3"
    assert Fanout._headers(store) == {"X-Decomp-Write-Secret": "s3cret"}
    assert Fanout._headers(tmp_path / "decomp.db") == {"X-Decomp-Write-Secret": "s3cret"}
    secret.unlink()
    assert Fanout._headers(store) == {}


@pytest.mark.skipif(mcp_gateway.built() is None, reason="needs a gateway build")
def test_a_running_gateway_refuses_writes_without_its_secret(tmp_path):
    gateway = mcp_gateway.Gateway(mcp_gateway.built(), "http://127.0.0.1:1/mcp", state=tmp_path / "answers.json")
    gateway.start()
    try:
        def status(headers):
            request = urllib.request.Request(f"http://127.0.0.1:{gateway.port}/internal/db-flush", data=b"",
                                             headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=20) as reply:
                    return reply.status
            except urllib.error.HTTPError as error:
                return error.code

        assert status({}) == 401
        assert status({"X-Decomp-Write-Secret": "guess"}) == 401
        assert status({"X-Decomp-Write-Secret": gateway.write_secret}) == 200
    finally:
        gateway.stop()


def test_a_key_is_let_through_so_many_times_a_minute(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(collab.time, "monotonic", lambda: clock[0])
    rate = collab.Rate()
    assert [rate.allow("a", 2) for _ in range(3)] == [True, True, False]
    assert rate.allow("b", 2)
    clock[0] += 61
    assert rate.allow("a", 2)


def _request(host, **headers):
    return Request({"type": "http", "client": (host, 5), "headers":
                    [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()]})


def test_only_the_tunnel_may_say_who_it_speaks_for():
    assert collab.caller(_request("127.0.0.1", cf_connecting_ip="203.0.113.9")) == "203.0.113.9"
    assert collab.caller(_request("192.168.1.4", cf_connecting_ip="203.0.113.9")) == "192.168.1.4"


class _Room:
    slug, fork, settings = "game", False, {"approve": False}

    def __init__(self):
        self.joined = []

    def invite_ok(self, code):
        return code == "good"

    def join(self, name, sha1):
        self.joined.append(name)
        return "token", name


def test_joins_are_limited_per_caller_and_per_room(monkeypatch):
    room = _Room()

    def join(client, invite="good"):
        return client.post("/collab/join?room=game", json={"invite": invite, "name": "eve", "sha1": ""})

    def app():
        return TestClient(collab.host_app(SimpleNamespace(), {"game": room}))

    monkeypatch.setattr(collab, "JOINS_PER_CALLER", 3)
    client = app()
    assert [join(client, "bad").status_code for _ in range(4)] == [400, 400, 400, 429]
    assert not room.joined

    monkeypatch.setattr(collab, "JOINS_PER_CALLER", 100)
    monkeypatch.setattr(collab, "JOINS_PER_ROOM", 2)
    client = app()
    for _ in range(5):  # a wrong invite spends none of the room's joins
        assert join(client, "bad").status_code == 400
    assert [join(client).status_code for _ in range(3)] == [200, 200, 400]
    assert "too many" in join(client).json()["error"] and len(room.joined) == 2
