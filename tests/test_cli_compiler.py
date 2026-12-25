"""`decomp compiler`: a project's default compiler shown and changed by the running app, asked as the window asks
(server.json's secret), with the Settings panel's defaults for omitted flags and its job followed to the end."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from decompnet.app import cli


@pytest.fixture
def app(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".decomp").mkdir(parents=True)
    monkeypatch.setenv("DECOMP_HOME", str(home))
    seen = {
        "requests": [],
        "project": {"platform": "n64", "compilers": ["gcc-a", "gcc-b", "gcc-c"],
                    "compiler": {"toolchain": "gcc-a", "name": "GCC A", "flags": ["-O2", "-G0"]}},
        "answer": {"job": "c1"},
        "jobs": {"c1": {"state": "done", "log": ["Checking 3 matched functions."],
                        "result": {"said": "Compiler settings saved; all affected matches checked."}}},
    }
    state = {"toolchains": [{"id": "gcc-a", "installed": True, "supported": True},
                            {"id": "gcc-b", "installed": True, "supported": True},
                            {"id": "gcc-c", "installed": False, "supported": True}],
             "consoles": [{"id": "n64", "compilers": [{"id": "gcc-a", "name": "GCC A"}, {"id": "gcc-b", "name": "GCC B"}]}]}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def answer(self, code, data):
            raw = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                return self.answer(200, {"app": "decomp-wtf", "version": __import__("decompnet").__version__})
            seen["requests"].append(("GET", self.path, None))
            if self.path.startswith("/api/job?id="):
                return self.answer(200, seen["jobs"][self.path.split("=", 1)[1]])
            if self.path == "/api/state":
                return self.answer(200, state)
            if "quick=1" in self.path and seen["project"].get("kind") == "fork":
                return self.answer(200, seen["project"] | {"compilers": []})
            return self.answer(200, seen["project"])

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
            seen["requests"].append(("POST", self.path, body))
            code = 400 if "error" in seen["answer"] else 200
            return self.answer(code, seen["answer"])

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (home / ".decomp" / "server.json").write_text(json.dumps({"port": server.server_address[1], "secret": "s3cret", "pid": 1}))
    yield seen
    server.shutdown()


def posted(app):
    return [body for method, _, body in app["requests"] if method == "POST"]


def sent(toolchain, flags):
    return {"slug": "a-game", "toolchain": toolchain, "flags": flags, "ranges": ""}


def test_without_a_compiler_it_shows_the_current_one_and_those_installed(app, capsys):
    assert cli.main(["compiler", "a-game"]) == 0
    out = capsys.readouterr().out
    assert "a-game: GCC A (gcc-a)" in out and "flags: -O2 -G0" in out
    assert "gcc-b  GCC B" in out
    assert "not installed (Compilers & tools): gcc-c" in out
    assert posted(app) == []


def test_flags_that_begin_with_a_dash_are_the_compilers(app, capsys):
    assert cli.main(["compiler", "a-game", "gcc-b", "-O1", "-G", "8", "-help", "-mips2 -g"]) == 0
    assert posted(app) == [sent("gcc-b", ["-O1", "-G", "8", "-help", "-mips2", "-g"])]
    out = capsys.readouterr().out
    assert "Checking 3 matched functions." in out and "all affected matches checked" in out


def test_omitted_flags_are_kept_for_the_same_compiler_and_defaulted_for_another(app):
    assert cli.main(["compiler", "a-game", "gcc-a"]) == 0
    assert cli.main(["compiler", "a-game", "gcc-b"]) == 0
    assert cli.main(["compiler", "a-game", "gcc-a", "--default-flags"]) == 0
    assert cli.main(["compiler", "--default-flags", "a-game", "gcc-a"]) == 0
    assert posted(app) == [sent("gcc-a", ["-O2", "-G0"]), sent("gcc-b", None), sent("gcc-a", None), sent("gcc-a", None)]


def test_a_compiler_that_is_not_the_games_is_refused_here(app, capsys):
    assert cli.main(["compiler", "a-game", "msvc"]) == 1
    assert "gcc-a, gcc-b, gcc-c" in capsys.readouterr().err
    assert posted(app) == []


def test_a_refusal_and_a_failed_job_are_reported(app, capsys):
    app["jobs"]["c1"] = {"state": "error", "log": [], "error": "2 matched functions wouldn't match."}
    assert cli.main(["compiler", "a-game", "gcc-b"]) == 1
    assert "wouldn't match" in capsys.readouterr().err
    app["answer"] = {"error": "a fork builds with the project's own compilers and flags"}
    assert cli.main(["compiler", "a-game", "gcc-b"]) == 1
    assert "refused: a fork builds" in capsys.readouterr().err


def test_a_compiler_per_file_takes_no_flags_and_says_which_files_stayed(app, capsys):
    app["project"]["kind"] = "fork"
    app["jobs"]["c1"]["result"] = {"switched": 4, "stayed": ["main.c keeps gcc-a"]}
    assert cli.main(["compiler", "a-game", "gcc-b", "-O2"]) == 1
    assert "give only the compiler" in capsys.readouterr().err
    assert cli.main(["compiler", "a-game", "gcc-b"]) == 0
    assert posted(app) == [sent("gcc-b", None)]
    out = capsys.readouterr().out
    assert "4 source file(s) built with gcc-b now; 1 kept theirs" in out and "main.c keeps gcc-a" in out


def test_a_build_that_sets_its_own_compilers_has_no_default(app, capsys):
    app["project"] |= {"kind": "fork", "compilers": []}
    assert cli.main(["compiler", "a-game"]) == 1
    assert "own build sets its compilers" in capsys.readouterr().err


def test_compiler_needs_the_app_running(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DECOMP_HOME", str(tmp_path / "empty"))
    assert cli.main(["compiler", "a-game", "gcc-b", "-O2"]) == 1
    assert "isn't running" in capsys.readouterr().err
