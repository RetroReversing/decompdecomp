"""`decomp api`: one of the running app's endpoints called from the command line, as the window calls it, so scripts
and agents need no helper of their own that keeps a copy of the secret (one in a temporary folder vanished on a
restart)."""

from __future__ import annotations

import json

from decompnet.app import cli, window
from tests.test_cli_agents import app  # noqa: F401 (the fake running app)


def test_gets_and_posts_with_the_windows_secret_and_prints_json(app, capsys):  # noqa: F811
    assert cli.main(["api", "/api/live?slug=a-game"]) == 0
    method, path, body, agent = app["requests"][-1]
    assert (method, path, body, agent) == ("GET", "/api/live?slug=a-game", None, f"{window.TOKEN_AGENT}s3cret")
    assert json.loads(capsys.readouterr().out)["sessions"][0]["id"] == "s1"
    assert cli.main(["api", "/api/permuter/offload", '{"slug": "a-game", "action": "start"}']) == 0
    assert app["requests"][-1][:3] == ("POST", "/api/permuter/offload", {"slug": "a-game", "action": "start"})
    assert json.loads(capsys.readouterr().out) == {"ok": True}


def test_says_what_went_wrong(app, capsys, tmp_path, monkeypatch):  # noqa: F811
    assert cli.main(["api", "/api/x", "{not json"]) == 2
    assert "isn't JSON" in capsys.readouterr().err
    assert cli.main(["api", "api/x"]) == 2
    app["fail"] = "no project 'nope' here"
    assert cli.main(["api", "/api/permuter/offload", '{"slug": "nope"}']) == 1
    assert "answered 400" in (err := capsys.readouterr().err) and "no project 'nope' here" in err
    monkeypatch.setenv("DECOMP_HOME", str(tmp_path / "elsewhere"))
    assert cli.main(["api", "/api/x"]) == 1
    assert "isn't running" in capsys.readouterr().err
