"""Faults that crash reports from users' apps showed, each one's smallest case."""
import errno
import logging
import os
import sqlite3
import subprocess
import urllib.error
from collections import OrderedDict
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from decompnet import arch, compiler, linuxvm, project, read_cache, toolchains
from decompnet.app import candidate_changes, room_matches
from decompnet.app.engine.briefs import BriefMixin
from decompnet.app.engine.compilers import CompilerMixin
from decompnet.app.twins import Twins
from decompnet.network import Network
from decompnet.project_views import ASM_COLUMNS
from decompnet.read_cache import ReadPending
from tests.test_lazy_project_stores import upgraded
from tests.test_project_database_migration import close


class TrimmedByAnother(dict):
    """A cache whose oldest entry another thread removes just after this one chose it."""
    def __iter__(self):
        oldest = next(super().__iter__())
        super().pop(oldest)
        return iter([oldest])


def test_two_threads_trimming_the_candidate_origins_dont_fail():
    net = SimpleNamespace(_candidate_origins=TrimmedByAnother({(1, n): {} for n in range(200)}))
    candidate_changes.remember(net, SimpleNamespace(id=2), {'id': 7}, 'int f;')
    assert len(net._candidate_origins) <= 128


def test_a_compiler_map_evicted_while_it_is_read_still_answers():
    class Evicting(OrderedDict):
        def get(self, key, default=None):
            value = super().get(key, default)
            self.pop(key, None)
            return value
    net = SimpleNamespace(is_rom=lambda proj: True, _cmaps=Evicting({281: ('key', 'the map')}), _cmap_key=lambda proj: 'key',
                          console=lambda proj: SimpleNamespace(features={arch.COMPILER_MAP}))
    assert CompilerMixin.compiler_map(net, {'id': 281}) == 'the map'


def test_a_peek_brings_a_database_from_an_older_version_up_to_date(tmp_path):
    """The project list reads each closed project's totals. After an update added a column, one project not opened
    since made the whole list fail."""
    path = upgraded(tmp_path)
    old = path.parent / 'project-databases' / '2.sqlite3'
    with sqlite3.connect(old) as db:
        triggers = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'view_%'")]
        for name in triggers:
            db.execute(f'DROP TRIGGER {name}')
        # the table as it was before the column (its own later one goes too: the update adds both)
        columns = [r[1] for r in db.execute('PRAGMA table_info(project_totals)') if r[1] not in ASM_COLUMNS]
        db.execute(f"CREATE TABLE older AS SELECT {','.join(columns)} FROM project_totals")
        db.execute('DROP TABLE project_totals')
        db.execute('CREATE TABLE project_totals(project_id INTEGER PRIMARY KEY, ' + ', '.join(
            f"{c} {'TEXT' if c == 'map_revision' else 'INTEGER'} NOT NULL DEFAULT 0" for c in columns if c != 'project_id') + ')')
        db.execute(f"INSERT INTO project_totals({','.join(columns)}) SELECT * FROM older")
        db.execute('DROP TABLE older')
    db.close()
    net = Network(path, project_databases=True)
    try:
        sql = 'SELECT p.name, t.inline_asm FROM projects p LEFT JOIN project_totals t ON t.project_id=p.id WHERE p.id=?'
        assert net.peek_project(2, sql, 2)['name'] == 'second'
        assert [row['name'] for row in net._project_files.peek(2, sql, 2, many=True)] == ['second']
        assert not net._project_files.opened  # closed again: a list must not keep every project open
        with pytest.raises(sqlite3.OperationalError, match='no such column'):
            net.peek_project(2, 'SELECT never_there FROM projects')
    finally:
        close(net)


def test_a_rom_project_without_a_compiler_reads_as_one_with_an_unknown_compiler(tmp_path):
    cfg = project.settings('{"kind": "rom", "compiler": {}, "probe": 1}')
    own = project.compiler_for(cfg, 0x80000000)
    assert (own['toolchain'], own['flags']) == ('', [])
    assert not toolchains.known('') and toolchains.installed('') is None
    with pytest.raises(toolchains.ToolchainError, match='no compiler set'):
        project.compiler_config(tmp_path, cfg)
    # a command of the project's own is a compiler, and a project on disk has none
    assert project.settings('{"kind": "rom", "compiler": {"cmd": ["cc"]}}')['compiler'] == {'cmd': ['cc']}
    assert 'compiler' not in project.settings('{"kind": "fork", "probe": 2}')


def test_a_room_host_without_a_compiler_doesnt_take_the_guests():
    saved = {'config': '{"kind": "rom", "compiler": {"toolchain": "ido-5.3", "flags": ["-O2"]}}'}
    class Db:
        def execute(self, sql, args):
            if sql.startswith('UPDATE projects'):
                saved['config'] = args[0]
            return SimpleNamespace(fetchone=lambda: dict(saved))
    net = SimpleNamespace(project_row=lambda slug: {'id': 1},
                          project_store=lambda pid: SimpleNamespace(tx=lambda: nullcontext(Db())))
    room_matches.sync_inputs(net, 'game', {'compiler_settings': {'compiler': {}, 'compiler_ranges': []}})
    assert project.settings(saved['config'])['compiler'] == {'toolchain': 'ido-5.3', 'flags': ['-O2']}


def test_a_donor_still_being_prepared_is_no_failure(caplog, monkeypatch):
    from decompnet.app import partial_reuse, shared_reuse
    asked = []
    def pending(self, agent, proj, other, *_):
        asked.append(other['slug'])
        raise ReadPending('Synthetic metadata is in flight')
    monkeypatch.setattr(Twins, '_search_donor', pending)
    monkeypatch.setattr(shared_reuse, 'compatible', lambda net, proj, **_: [{'id': n, 'slug': f'd{n}', 'name': 'd'} for n in (2, 3)])
    monkeypatch.setattr(shared_reuse, 'discover', lambda *a, **k: None)
    monkeypatch.setattr(partial_reuse, 'run', lambda *a, **k: 0)
    store = SimpleNamespace(all=lambda *a: [{'id': 5}])
    net = SimpleNamespace(project_row=lambda slug: {'id': 1, 'slug': slug}, _project=lambda slug: {'id': 1, 'slug': slug},
                          fork_slug=lambda slug: None, is_rom=lambda proj: True, links={}, cfg=lambda proj: {},
                          peek_project=lambda *a, **k: None,
                          project_store=lambda pid: store, local_agent=lambda name: (None, None))
    twins = Twins.__new__(Twins)
    twins.net = net
    twins.prints = lambda proj: {5: SimpleNamespace(asm=False, size=4096, key='k')}
    with caplog.at_level(logging.ERROR):
        assert twins.across_games('game') == 0
    assert asked == ['d2', 'd3'] and not caplog.records


def test_warming_a_project_whose_row_is_pending_still_starts_its_drafts(monkeypatch):
    monkeypatch.setattr(read_cache, 'PATIENT_PAUSE', 0)
    started = []
    class Briefs(BriefMixin):
        drafter = SimpleNamespace(start=started.append)
        def _project(self, slug):
            raise ReadPending('Synthetic metadata is in flight')
    from decompnet.app.engine import briefs
    monkeypatch.setattr(briefs.threading, 'Thread', lambda target, **_: SimpleNamespace(start=target))
    Briefs().warm_briefs_soon('game')
    assert started == ['game']


@pytest.mark.parametrize('error, said', [
    (urllib.error.URLError(OSError(8, 'nodename nor servname provided, or not known')), "Couldn't reach example.org"),
    (urllib.error.HTTPError('https://example.org/a.zip', 503, 'busy', {}, None), 'HTTP 503')])
def test_a_download_without_a_network_says_so(tmp_path, monkeypatch, error, said):
    def refuse(*args, **kwargs):
        raise error
    monkeypatch.setattr(toolchains.urllib.request, 'urlopen', refuse)
    with pytest.raises(toolchains.ToolchainError, match=said):
        toolchains._download('https://example.org/a.zip', tmp_path / 'a.zip', lambda line: None)
    assert not list(tmp_path.iterdir())


def test_a_compile_refused_a_process_is_started_again(tmp_path, monkeypatch):
    tries = []
    real = compiler.spawner.Popen
    def launch(*args, **kwargs):
        tries.append(1)
        if len(tries) < 3:
            raise BlockingIOError(errno.EAGAIN, 'Resource temporarily unavailable')
        return real(*args, **kwargs)
    monkeypatch.setattr(compiler, 'LAUNCH_PAUSES', (0, 0, 0))
    monkeypatch.setattr(compiler.spawner, 'Popen', launch)
    monkeypatch.setattr(compiler, '_wrap', lambda cfg, work, args, **_: args)
    done = compiler._exec_driver(compiler.CompilerConfig([], sandbox='none'), tmp_path, ['/bin/echo', 'built'], 20)
    assert done.returncode == 0 and done.stdout.strip() == 'built' and len(tries) == 3


@pytest.mark.parametrize('slow, step', [('stop', 'stopping it'), ('start', 'starting it')])
def test_a_failed_vm_restart_names_its_step_in_the_reported_words(monkeypatch, caplog, slow, step):
    def plain(args, timeout=30, **_):
        if args[1] == slow:
            raise subprocess.TimeoutExpired(args, timeout)
        return subprocess.CompletedProcess(args, 0, b'', b'')
    monkeypatch.setattr(linuxvm, '_plain', plain)
    monkeypatch.setattr(linuxvm, 'executable', lambda name: name)
    monkeypatch.setattr(linuxvm, '_status', linuxvm._status)
    linuxvm._restarting.acquire()
    with caplog.at_level(logging.ERROR, logger='decompdecomp'):
        linuxvm._restart()
    assert [step in str(r.msg) for r in caplog.records if r.levelno == logging.ERROR] == [True]


def test_a_compiler_map_windows_holds_open_for_a_moment_is_still_replaced(tmp_path, monkeypatch):
    # An error report: a DS project's file_compilers.json could not be replaced while a build read it (WinError 5).
    from decompnet import atomic_files
    from decompnet.consoles.nds import scratch
    path = scratch.compilers_file(tmp_path, "usa")
    path.parent.mkdir(parents=True)
    refused, real, waits = [], os.replace, []

    def replace(temporary, target):
        if len(refused) < 2:
            refused.append(target)
            raise PermissionError(13, "Access is denied")
        real(temporary, target)
    monkeypatch.setattr(atomic_files, "os", SimpleNamespace(name="nt", replace=replace))
    monkeypatch.setattr(atomic_files.time, "sleep", waits.append)
    scratch.set_file_compiler(tmp_path, "usa", "src/a.c", "DS/1.2/sp4", "DS/2.0/sp1")
    assert scratch.file_compilers(tmp_path, "usa") == {"src/a.c": "1.2/sp4"}
    assert len(waits) == 2

    def never(temporary, target):
        raise PermissionError(13, "Access is denied")
    monkeypatch.setattr(atomic_files, "os", SimpleNamespace(name="nt", replace=never))
    with pytest.raises(PermissionError):  # (really not allowed: said, not retried for ever)
        scratch.set_file_compiler(tmp_path, "usa", "src/a.c", "DS/2.0/sp1", "DS/2.0/sp1")


def test_a_page_closed_while_it_sends_a_request_is_no_application_error():
    import asyncio

    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    from decompnet.app.server import answer_disconnects

    async def route(request):
        return JSONResponse(await request.json())
    app = Starlette(routes=[Route("/api/manual-mcp", route, methods=["POST"])])
    answer_disconnects(app)
    sent = []

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)
    scope = {"type": "http", "method": "POST", "path": "/api/manual-mcp", "raw_path": b"/api/manual-mcp", "headers": [],
             "query_string": b"", "root_path": "", "scheme": "http", "server": ("127.0.0.1", 1), "http_version": "1.1"}
    asyncio.run(app(scope, receive, send))
    assert sent[0]["status"] == 499
