"""A data home ends only processes it started itself (home_identity.py).

A copy of a home's database, opened in a scratch home as AGENTS.md describes, still holds the pids of the original
app's running agents, with matching start times: starting the copy ended the original's agents. A copy of the whole
`.decomp` folder also brought the original's server.json, through which `decomp stop` would quit the original's app.
Every process here is a sleeping Python the test started."""

import http.server
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading

import pytest

from decompnet import compiler_processes, home_identity
from decompnet.app import agents, cli, folder_owner
from decompnet.app.engine import RomNetwork
from decompnet.writer_gate import WriterGate

URL = "http://127.0.0.1:9/mcp"
ENDS_WITHIN = 10  # seconds a signalled stub gets to be gone
posix_only = pytest.mark.skipif(os.name == "nt", reason="Windows ends leftovers through job objects, not stored pids")


@pytest.fixture
def stub():
    """Starts sleeping processes in a group of their own, as a helper's agent is; ends them after the test."""
    started = []

    def start(env=None):
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True,
                                env=dict(os.environ, **(env or {})))
        started.append(proc)
        return proc
    yield start
    for proc in started:
        if proc.poll() is None:
            proc.kill()
        proc.wait(ENDS_WITHIN)


def _manager(home):
    home.mkdir(parents=True, exist_ok=True)
    return agents.Manager(RomNetwork(home / "decomp.db", home), home, URL)


def _crashed_with(home, proc):
    """A home whose app went away while a helper worked: its record still names the helper's process."""
    manager = _manager(home)
    helper = manager._record("game", "opencode", "opencode-1", "opencode-1", {})
    helper.state, helper.proc, helper.pid_start = "working", proc, agents._proc_start(proc.pid)
    assert helper.pid_start is not None
    manager._save(helper)
    return manager


def _marks(home):
    """What a helper of this home carries in its environment (Manager._command, tests/test_agents.py)."""
    return {agents.HELPER_ENV: str(home), agents.HELPER_HOME_ENV: home_identity.of(home)}


def _backup(source, home):
    home.mkdir(parents=True)
    with sqlite3.connect(source / "decomp.db") as original, sqlite3.connect(home / "decomp.db") as copy:
        original.backup(copy)


def _forget_owner(home):
    """The record as an app from before owners were kept wrote it."""
    with sqlite3.connect(home / "decomp.db") as db:
        db.execute("UPDATE helpers SET pid_home=NULL, home=NULL")


@posix_only
def test_a_copied_home_leaves_the_originals_helper_running(tmp_path, stub):
    proc = stub()
    _crashed_with(tmp_path / "home", proc)
    _backup(tmp_path / "home", tmp_path / "copy")
    copied = _manager(tmp_path / "copy")
    assert proc.poll() is None
    (helper,) = copied.sessions.values()
    assert helper.state == "stopped" and helper.stopped_by == agents.BY_COPY
    copied.shutdown()  # quitting the copy leaves it too
    assert proc.poll() is None


@posix_only
def test_a_home_still_ends_its_own_leftover_helper(tmp_path, stub):
    proc = stub()
    _crashed_with(tmp_path / "home", proc)
    _manager(tmp_path / "home")
    assert proc.wait(ENDS_WITHIN) is not None


@posix_only
def test_a_renamed_home_still_ends_its_own_leftovers(tmp_path, stub):
    """A path would take the renamed home for a copy; its folder is still the same one."""
    recorded = stub()
    _crashed_with(tmp_path / "home", recorded)
    # what the helper started outside its group is found by its environment, which names the old path
    stray = stub(_marks(tmp_path / "home"))
    (tmp_path / "home").rename(tmp_path / "renamed")
    _manager(tmp_path / "renamed")
    assert recorded.wait(ENDS_WITHIN) is not None and stray.wait(ENDS_WITHIN) is not None


@posix_only
def test_a_copy_put_in_the_originals_place_leaves_its_processes(tmp_path, stub):
    recorded = stub()
    _crashed_with(tmp_path / "home", recorded)
    stray = stub(_marks(tmp_path / "home"))
    (tmp_path / "home").rename(tmp_path / "original")
    _backup(tmp_path / "original", tmp_path / "home")
    _manager(tmp_path / "home").shutdown()
    assert recorded.poll() is None and stray.poll() is None


@posix_only
def test_a_record_from_before_owners_is_nobodys(tmp_path, stub):
    """It may have come with a copy, so no home ends it by its pid. The original still finds what it started by the
    home's path in the environment, which those apps set too."""
    unmarked = stub()
    _crashed_with(tmp_path / "home", unmarked)
    marked = stub({agents.HELPER_ENV: str(tmp_path / "home")})
    _forget_owner(tmp_path / "home")
    _backup(tmp_path / "home", tmp_path / "copy")
    _manager(tmp_path / "copy")
    assert unmarked.poll() is None and marked.poll() is None
    _manager(tmp_path / "home")
    assert marked.wait(ENDS_WITHIN) is not None
    assert unmarked.poll() is None  # the cost: a leftover whose environment can't be read runs on


def test_a_database_from_before_owners_gets_the_column(tmp_path):
    net = RomNetwork(tmp_path / "decomp.db", tmp_path)
    before = next(s for s in agents.SCHEMA if "EXISTS helpers(" in s).replace("pid_home TEXT, home TEXT, ", "")
    with net.store.tx() as db:
        db.execute(before)
        assert not {"pid_home", "home"} & {r[1] for r in db.execute("PRAGMA table_info(helpers)")}
    manager = agents.Manager(net, tmp_path, URL)
    manager._save(manager._record("game", "opencode", "opencode-1", "opencode-1", {}))
    row = manager.net.store.one("SELECT pid_home, home FROM helpers")
    assert row["pid_home"] is None and row["home"] == home_identity.mark(tmp_path)


@pytest.fixture
def started(monkeypatch):
    """Homes whose helpers never run an agent: the names of those resume() or the user launched."""
    names = []
    monkeypatch.setattr(agents.Manager, "_prepare", lambda self, slug: None)
    monkeypatch.setattr(agents.Manager, "_run", lambda self, s: names.append(s.agent_name))
    return names


def _with_helper(home, state="working"):
    """A home with a project and one helper on it, its app gone without a word."""
    manager = _manager(home)
    with manager.net.store.tx() as db:
        db.execute("INSERT INTO projects(slug,name,description,arch,big_endian,root,config) "
                   "VALUES('game','Game','','mips',0,?,?)", (str(home), json.dumps({"kind": "rom"})))
    helper = manager._record("game", "opencode", "opencode-1", "opencode-1", {})
    helper.state = state
    manager._save(helper)
    return manager, helper


def _left_alone(home, started):
    """The copy resumes nothing, now or at its next start, says why, and the user can still start the helper."""
    for _ in range(2):
        copied = _manager(home)
        assert copied.resume() == [] and started == []
        (helper,) = copied.sessions.values()
        assert (helper.state, helper.stopped_by, helper.why) == ("stopped", agents.BY_COPY, agents.COPIED_WHY)
    copied.restart(helper.id)
    helper.thread.join(ENDS_WITHIN)
    assert started == ["opencode-1"]
    assert _manager(home).resume() == [helper.id]  # it works here now, so this home carries it on


@pytest.mark.parametrize("state", agents.LIVE)
def test_a_copy_does_not_carry_on_the_originals_working_helpers(tmp_path, started, state):
    """A scratch app on a copied database started two of the user's helpers within a minute."""
    _with_helper(tmp_path / "home", state)
    _backup(tmp_path / "home", tmp_path / "copy")
    _left_alone(tmp_path / "copy", started)


def test_a_copy_does_not_carry_on_helpers_the_original_quit_with(tmp_path, started):
    manager, helper = _with_helper(tmp_path / "home")
    manager.shutdown()
    row = manager.net.store.one("SELECT pid_home, stopped_by FROM helpers")
    assert row["pid_home"] is None and row["stopped_by"] == agents.BY_QUIT
    _backup(tmp_path / "home", tmp_path / "copy")
    _left_alone(tmp_path / "copy", started)
    assert _manager(tmp_path / "home").resume() == [helper.id]  # the original still does


def test_a_copy_does_not_retry_a_helper_paused_on_the_tool_connection(tmp_path, started):
    manager, helper = _with_helper(tmp_path / "home", "paused")
    helper.why = "The app's tool connection is unavailable."
    manager._save(helper)
    _backup(tmp_path / "home", tmp_path / "copy")
    _left_alone(tmp_path / "copy", started)


def test_a_copy_keeps_what_the_user_stopped_as_it_was(tmp_path, started):
    manager, helper = _with_helper(tmp_path / "home")
    manager.stop(helper.id)
    _backup(tmp_path / "home", tmp_path / "copy")
    copied = _manager(tmp_path / "copy")
    assert copied.resume() == [] and copied.sessions[helper.id].stopped_by == agents.BY_YOU


@pytest.mark.parametrize("quits", [False, True])
@pytest.mark.parametrize("renamed", [False, True])
def test_a_home_carries_on_its_own_helpers(tmp_path, started, quits, renamed):
    manager, helper = _with_helper(tmp_path / "home")
    if quits:
        manager.shutdown()
    home = tmp_path / "home"
    if renamed:
        home = home.rename(tmp_path / "renamed")
    assert _manager(home).resume() == [helper.id]


@pytest.mark.parametrize("quits", [False, True])
def test_a_home_carries_on_helpers_from_before_records_named_it(tmp_path, started, quits):
    manager, helper = _with_helper(tmp_path / "home")
    if quits:
        manager.shutdown()
    _forget_owner(tmp_path / "home")
    assert _manager(tmp_path / "home").resume() == [helper.id]


def test_an_older_copys_project_still_names_the_original(tmp_path, started):
    """A record from before helpers named their home: the owner of the project's folders tells the copy."""
    _, helper = _with_helper(tmp_path / "home")
    owner = {"home": str((tmp_path / "home/decomp.db").resolve()), "folders": []}
    with sqlite3.connect(tmp_path / "home/decomp.db") as db:
        db.execute("UPDATE projects SET config=?", (json.dumps({"kind": "rom", folder_owner.KEY: owner}),))
    _forget_owner(tmp_path / "home")
    _backup(tmp_path / "home", tmp_path / "copy")
    copied = _manager(tmp_path / "copy")
    assert copied.resume() == [] and copied.sessions[helper.id].stopped_by == agents.BY_COPY
    assert _manager(tmp_path / "home").resume() == [helper.id]


def test_a_home_mark_survives_a_new_device_number(tmp_path):
    """A drive can be numbered differently after the computer starts again; a copy has another inode."""
    home, copy = tmp_path / "home", tmp_path / "copy"
    home.mkdir()
    copy.mkdir()
    identity, _, path = home_identity.mark(home).partition(" ")
    device, _, inode = identity.partition("-")
    assert not home_identity.foreign(home, f"{int(device) + 1}-{inode} {path}")
    assert home_identity.foreign(home, f"{device}-{int(inode) + 1} {path}")  # a copy put in its place
    assert home_identity.foreign(copy, home_identity.mark(home))
    # what records kept before marks: the identity alone
    assert not home_identity.foreign(home, f"{int(device) + 1}-{inode}") and home_identity.foreign(copy, identity)
    assert not home_identity.foreign(home, None) and not home_identity.foreign(tmp_path / "gone", "1-2 /home")


@posix_only
def test_leftovers_are_told_apart_by_their_proc_environment(tmp_path, stub, monkeypatch):
    """Linux reads /proc/<pid>/environ: stand-in files for it, so this runs on macOS too."""
    home, other = tmp_path / "home", tmp_path / "other"
    home.mkdir()
    other.mkdir()
    ours, copys, older = stub(), stub(), stub()
    for proc, marks in ((ours, {**_marks(home), agents.HELPER_ENV: "/its/old/path"}),
                        (copys, {**_marks(other), agents.HELPER_ENV: str(home)}),
                        (older, {agents.HELPER_ENV: str(home)})):
        folder = tmp_path / "proc" / str(proc.pid)
        folder.mkdir(parents=True)
        (folder / "environ").write_bytes(b"\0".join(f"{k}={v}".encode() for k, v in marks.items()) + b"\0")
    manager = agents.Manager.__new__(agents.Manager)
    manager.home = home
    monkeypatch.setattr(agents, "PROCFS", tmp_path / "proc")
    monkeypatch.setattr(agents.sys, "platform", "linux")
    assert manager._strays() == {ours.pid, older.pid}


@posix_only
@pytest.mark.parametrize("where, owner, ended", [("home", True, True), ("copy", True, False), ("home", False, False)])
def test_leftover_compilers_are_ended_by_the_home_that_started_them(tmp_path, stub, monkeypatch, where, owner, ended):
    """The app that started the compiler is gone: its own home ends the group, a copied folder's records don't."""
    proc = stub()
    folder = tmp_path / "home/compiler-processes"
    folder.mkdir(parents=True)
    monkeypatch.setattr(compiler_processes, "_folder", folder)
    monkeypatch.setattr(compiler_processes, "_groups", {proc.pid: {"owner": os.getpid(), "group": proc.pid, "members": {}}})
    compiler_processes._record()
    file = folder / f"{proc.pid}.json"
    record = json.loads(file.read_text())
    assert record["members"]
    record["owner_birth"] = "an app that has ended"
    if not owner:
        del record["home"]
    file.write_text(json.dumps(record))
    shutil.copytree(tmp_path / "home", tmp_path / "copy")
    place = tmp_path / where / "compiler-processes"
    assert compiler_processes.cleanup(place) == int(ended)
    assert not list(place.glob("*.json"))
    if ended:
        assert proc.wait(ENDS_WITHIN) is not None
    else:
        assert proc.poll() is None


def test_a_copied_server_json_never_quits_the_originals_app(tmp_path, monkeypatch, capsys):
    """The copy's server.json names the original's port and secret: `decomp stop` there quit the original."""
    quits = []

    class App(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"app": "decomp-wtf", "version": "0.0.1"}).encode())

        def do_POST(self):
            quits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")
            threading.Thread(target=server.shutdown, daemon=True).start()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), App)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    internal = tmp_path / "home/.decomp"
    internal.mkdir(parents=True)
    (internal / "server.json").write_text(json.dumps({"port": server.server_address[1], "secret": "s", "pid": os.getpid()}))
    with WriterGate(internal / "server-instance").hold() as admitted:
        assert admitted
        shutil.copytree(tmp_path / "home", tmp_path / "copy")
        monkeypatch.setenv("DECOMP_HOME", str(tmp_path / "copy"))
        assert cli.stop(None) == 0 and "is not running" in capsys.readouterr().out
        # an older app is replaced by a newer one starting in its home, never by one starting in a copy
        assert cli.replace_older(tmp_path / "copy/.decomp/server.json", log=lambda *_: None) is None
        assert quits == []
        monkeypatch.setenv("DECOMP_HOME", str(tmp_path / "home"))
        assert cli.stop(None) == 0
    server.server_close()
    assert quits == ["/api/quit"]
