"""`decomp restore`: a forked repository's saved progress restored by the running app, after removing the project of
the same game it names with --replace. Everything that could refuse is checked before anything is removed."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from decompnet.app import cli

SHA = "a" * 40


@pytest.fixture
def app(tmp_path, monkeypatch):
    fork = tmp_path / "fork"
    fork.mkdir()
    (fork / "decompdecomp.json").write_text(json.dumps({"format": 2, "game": {"sha1": SHA}}))
    game = tmp_path / "rom.gba"
    game.write_bytes(b"game")
    seen = {"posts": [], "game": str(game), "sha1": SHA,
            "projects": {"fork": {"folder": str(fork)}, "old": {"folder": "/x/old", "rom": {"sha1": SHA}},
                         "other": {"folder": "/x/other", "rom": {"sha1": "b" * 40}}},
            "job": {"state": "done", "log": [], "result": {"slug": "new", "matched": 7}}}

    def ask(running, path, body=None, timeout=60):
        if body is not None:
            seen["posts"].append((path, body))
            return {"job": "j"}
        return seen["projects"][path.split("slug=")[1]]

    monkeypatch.setattr(cli, "_running_app", lambda: {"port": 1, "secret": "s"})
    monkeypatch.setattr(cli, "_ask", ask)
    monkeypatch.setattr(cli, "_follow", lambda running, job: seen["job"])
    monkeypatch.setattr("decompnet.consoles.identify", lambda path: SimpleNamespace(
        read_game=lambda *_: SimpleNamespace(info={"sha1": seen["sha1"]})))
    return seen


def test_restore_replaces_the_named_project_then_runs_setup(app, capsys):
    assert cli.main(["restore", "fork", "--game", app["game"], "--replace", "old", "--yes"]) == 0
    assert app["posts"] == [("/api/delete", {"slug": "old"}),
                            ("/api/fork/setup", {"slug": "fork", "path": app["game"], "confirmed": True})]
    assert "restored new: 7 matched" in capsys.readouterr().out


@pytest.mark.parametrize("replace,sha1,why", [
    ("other", SHA, "isn't a project of the same game"),
    ("old", "c" * 40, "isn't the game this progress was saved from"),
    ("fork", SHA, "the other project"),
])
def test_restore_removes_nothing_when_something_does_not_match(app, capsys, replace, sha1, why):
    app["sha1"] = sha1
    assert cli.main(["restore", "fork", "--game", app["game"], "--replace", replace, "--yes"]) == 1
    assert app["posts"] == []
    assert why in capsys.readouterr().err


def test_restore_asks_before_removing(app, capsys):
    assert cli.main(["restore", "fork", "--game", app["game"], "--replace", "old"]) == 1
    assert app["posts"] == []
