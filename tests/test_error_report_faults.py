"""Faults that crash reports from users' apps showed, each one's smallest case."""
import errno
import json
import logging
import os
import shutil
import sqlite3
import subprocess
import urllib.error
from collections import OrderedDict
from contextlib import nullcontext
from pathlib import Path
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


def test_a_reuse_check_without_a_time_limit_still_gets_its_native_answers():
    """A search the user starts has no deadline: waiting for an infinite time raised OverflowError."""
    import threading

    from decompnet.app import rust_permuter
    server = object.__new__(rust_permuter.LaneServer)
    server.lock, server.ident, server.judge_batches, server.judge_scores = threading.Lock(), 0, {}, {}
    def answer(request):
        waiting = (server.judge_batches if request['cmd'] == 'judge_batch' else server.judge_scores)[request['ident']]
        waiting[1] = {'results': [{'id': 0, 'score': 4}]}
        threading.Timer(.05, waiting[0].set).start()
    server.send = answer
    assert server.judge_batch([{'id': 0}], timeout=float('inf')) == [{'id': 0, 'score': 4}]
    assert server.judge_score('plan', 'int f;', timeout=float('inf'))


def test_a_manual_connection_is_revoked_after_the_last_project_is_gone(tmp_path):
    from decompnet.app import manual_mcp
    from decompnet.app.support import Settings
    net = Network(upgraded(tmp_path), project_databases=True)
    try:
        settings = Settings(tmp_path / 'settings.json')
        connection = manual_mcp.create(net, settings, manual_mcp.ALL)
        net.project_stores = lambda: [(net.store, [])]  # what it answers without a project
        manual_mcp.revoke(net, settings, connection['id'])
        assert not manual_mcp.connections(settings)
        assert net.store.one('SELECT origin FROM agents WHERE id=?', connection['id'])['origin'] == 'manual-mcp:revoked'
    finally:
        close(net)


def test_a_stopped_cross_game_check_is_not_logged_as_a_failure(caplog):
    from decompnet.app import maintenance_tasks, twins
    job = twins.Job()
    def stopped(progress):
        raise RuntimeError('Cross-game check stopped.')
    job.cross_report = stopped
    maintenance_tasks.apply_fields(job, {'progress': {'phase': 'one'}})
    assert [r for r in caplog.records if r.levelno >= logging.ERROR]  # a callback that fails by itself is still said
    caplog.clear()
    job.stop.set()
    maintenance_tasks.apply_fields(job, {'progress': {'phase': 'two'}})
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


def test_startup_tasks_leave_a_project_whose_game_file_is_gone(tmp_path):
    import json

    from decompnet.app.engine import RomNetwork
    from decompnet.app.project_activity import with_game
    net = RomNetwork(tmp_path / 'test.db', tmp_path)
    folder = tmp_path / 'game'
    folder.mkdir()
    with net.store.tx() as db:
        db.execute('INSERT INTO projects(slug,name,arch,root,config) VALUES(?,?,?,?,?)',
                   ('game', 'Game', 'arm', str(folder), json.dumps({'kind': 'rom', 'platform': 'gba', 'rom': {'file': 'baserom.gba'}})))
    ran, said = [], []
    task = with_game(net, lambda slug, log: ran.append(slug))
    task('game', said.append)
    assert not ran and 'game file is missing' in said[0] and 'baserom.gba' in said[0]
    (folder / 'baserom.gba').write_bytes(b'game')
    task('game', said.append)
    assert ran == ['game']
    (folder / 'baserom.gba').unlink()
    folder.rmdir()
    task('game', said.append)
    assert ran == ['game'] and 'folder is missing' in said[1]


def test_the_pages_scripts_are_named_by_what_they_hold(tmp_path):
    """After an update a browser ran an old script beside the new ones split out of it (`redeclaration of let ...`)."""
    from decompnet.app import error_reports, frontend_reload
    (tmp_path / 'a.js').write_text('let one;')
    first = frontend_reload.asset_version(tmp_path)
    assert frontend_reload.asset_version(tmp_path) == first
    (tmp_path / 'a.js').write_text('let one, two;')
    assert frontend_reload.asset_version(tmp_path) != first
    page = '<script defer src="/assets/js/a.js"></script><link href="/assets/a.css"><link href="/assets/icon.svg">'
    assert frontend_reload.versioned(page, 'abc') == ('<script defer src="/assets/js/a.js?v=abc"></script>'
                                                      '<link href="/assets/a.css?v=abc"><link href="/assets/icon.svg">')
    report = error_reports.page_report('SyntaxError: x', 'http://127.0.0.1:6464/assets/js/a.js?v=abc:3:1', '')
    assert report['trace'] == 'a.js:3:1'


def test_a_repair_that_keeps_ending_its_worker_is_a_said_failure(monkeypatch):
    """An offloaded call whose workers all ended got the crash record's empty answer, a dict, and read it as a line."""
    from decompnet.app import deep_proposals, draft_repairs, offload
    from decompnet.network import NetworkError
    asked = []

    class Ending:
        closed = SimpleNamespace(is_set=lambda: False)

        def run(self, request, check, handlers=None):
            asked.append(request)
            error = deep_proposals.WorkerStopped('Local proposal generator stopped (killed by signal 9).')
            error.stage = 'left from the request before'
            raise error
    monkeypatch.setattr(deep_proposals, 'Worker', Ending)
    monkeypatch.setattr(draft_repairs, '_IDLE_WORKERS', [])
    with pytest.raises(NetworkError, match='some_repairs.variants kept stopping'):
        offload._remote('some_repairs.variants', lambda source: pytest.fail('it must not run in the app'), ('int f;',), {})
    assert len(asked) == 3 and set(asked) == {asked[0]} and asked[0].startswith(b'P')  # never rewritten as another request


def test_an_answer_cut_off_by_its_workers_end_is_a_lost_worker():
    import io
    import queue
    import threading

    from decompnet.app import deep_proposals
    worker = object.__new__(deep_proposals.Worker)
    worker.lines, worker.closed = queue.Queue(), threading.Event()
    worker.process = SimpleNamespace(stdout=io.BytesIO(b'{"candidates": []}\n{"candidates": ["int f'))
    worker.read()
    assert [worker.lines.get_nowait() for _ in range(2)] == [b'{"candidates": []}\n', None] and worker.lines.empty()


def test_a_manual_connection_is_revoked_while_a_project_is_being_removed(tmp_path):
    from decompnet.app import manual_mcp
    from decompnet.app.support import Settings
    net = Network(upgraded(tmp_path), project_databases=True)
    try:
        settings = Settings(tmp_path / 'settings.json')
        connection = manual_mcp.create(net, settings, manual_mcp.ALL)
        first = net.store.one('SELECT id FROM projects ORDER BY id')['id']
        net._project_files._mark_removed(net.project_store(first))  # remove()'s first step: the catalog still lists it
        manual_mcp.revoke(net, settings, connection['id'])
        assert net.store.one('SELECT origin FROM agents WHERE id=?', connection['id'])['origin'] == 'manual-mcp:revoked'
    finally:
        close(net)


def test_a_job_asked_for_while_the_app_quits_is_answered():
    from starlette.applications import Starlette
    from starlette.routing import Route
    from starlette.testclient import TestClient

    from decompnet.app.server import answer_refusals
    from decompnet.app.support import Jobs
    jobs = Jobs()
    jobs.shutdown()

    async def route(request):
        jobs.start('find-rom', lambda log: None)
    app = Starlette(routes=[Route('/api/fork/find-rom', route, methods=['POST'])])
    answer_refusals(app)
    answer = TestClient(app).post('/api/fork/find-rom')
    assert answer.status_code == 400 and 'shutting down' in answer.json()['error']


@pytest.mark.skipif(os.name == 'nt', reason='runs echo')
def test_a_build_step_whose_program_was_just_written_is_started_again(tmp_path, monkeypatch):
    from decompnet.forks import project as forks
    tries, real = [], subprocess.Popen

    def launch(*args, **kwargs):
        tries.append(1)
        if len(tries) < 3:
            raise OSError(errno.ETXTBSY, 'Text file busy')
        return real(*args, **kwargs)
    monkeypatch.setattr(forks, 'LAUNCH_PAUSES', (0, 0, 0))
    monkeypatch.setattr(forks.subprocess, 'Popen', launch)
    step = SimpleNamespace(root=tmp_path, build_invocation=lambda cmd, log, platform: (cmd, dict(os.environ)))
    code, out, _ = forks.ForkProject._execute(step, ['/bin/echo', 'built'], lambda *_: None, 20, None)
    assert code == 0 and out == ['built'] and len(tries) == 3


def test_a_range_check_reads_what_a_ps3_target_needs():
    import json

    from decompnet import consoles
    from decompnet.app.rangecheck import JUDGE_COLUMNS
    db = sqlite3.connect(':memory:')
    db.row_factory = sqlite3.Row
    columns = [c.strip() for c in JUDGE_COLUMNS.split(',')]
    db.execute(f"CREATE TABLE functions({', '.join(columns)})")
    db.execute('INSERT INTO functions(name,vram,target,relocs,meta) VALUES(?,?,?,?,?)',
               ('f', 0x10000, bytes(4), '[]', json.dumps({'toc': 0x2000})))
    row = db.execute(f'SELECT {JUDGE_COLUMNS} FROM functions').fetchone()
    assert consoles.get('ps3').target_from_row(row, {}).toc == 0x2000


@pytest.mark.parametrize('write', ['source', 'manifest'])
def test_a_source_file_windows_holds_open_for_a_moment_is_still_written(tmp_path, monkeypatch, write):
    """A compile's trial, or its undo, could not replace a unit's source while a build read it (WinError 5): the tool call
    failed, and a failed undo left the trial's C in the project."""
    from decompnet import atomic_files
    from decompnet.app import forkengine
    from decompnet.forks import project as fork_project
    refused, real = [], os.replace

    def replace(temporary, target):
        if len(refused) < 2:
            refused.append(target)
            raise PermissionError(13, 'Access is denied')
        real(temporary, target)
    path = tmp_path / ('unit.c' if write == 'source' else '.decomp.wtf.json')
    path.write_text('int trial;\n')
    monkeypatch.setattr(atomic_files, 'os', SimpleNamespace(name='nt', replace=replace))
    monkeypatch.setattr(atomic_files.time, 'sleep', lambda seconds: None)
    if write == 'source':
        forkengine._rewrite(path, 'int original;\n')
        assert path.read_text() == 'int original;\n'
    else:
        fork_project.write_manifest(tmp_path, {'a': 1})
        assert json.loads(path.read_text()) == {'a': 1}
    assert len(refused) == 2 and list(tmp_path.iterdir()) == [path]  # (no temporary file stays)


def test_a_search_stopped_while_library_units_are_built_ends_without_a_fault(monkeypatch, caplog):
    """The compile that prepares a unit raises the Stop: it was logged as a fault and the search went on."""
    from decompnet.app import library_units
    stopped = RuntimeError('Deep pass stopped.')

    def raises(*_):
        raise stopped
    monkeypatch.setattr(library_units, 'trials', raises)
    with pytest.raises(RuntimeError, match='Deep pass stopped'):
        library_units.run(SimpleNamespace(net=None, check=raises), None, {}, {'name': 'f'}, '', '', {})
    assert not caplog.records
    assert not library_units.run(SimpleNamespace(net=None, check=lambda: None), None, {}, {'name': 'f'}, '', '', {})
    assert 'library units could not be built for f' in caplog.text  # a real fault is still said


@pytest.mark.parametrize('always_run', [False, True])
def test_the_threads_of_a_job_wait_for_shared_metadata_as_the_job_does(monkeypatch, always_run):
    """The identical-code search of every game ended on one trial whose game another task was still reading: the job
    waits up to ten minutes for that, its trials' threads asked once each."""
    from decompnet.app.purpose_work import Executor
    monkeypatch.setattr(read_cache, 'PATIENT_PAUSE', 0)
    misses = [read_cache.PATIENT_ATTEMPTS + 2]

    def prints():
        if misses[0]:
            misses[0] -= 1
            raise ReadPending('Synthetic metadata is in flight')
        return 'prints'
    with Executor(1, purpose='Synthetic', always_run=always_run) as pool:
        with read_cache.patient(attempts=read_cache.JOB_ATTEMPTS):
            waited = pool.submit(read_cache.patiently, prints)
        assert waited.result(10) == 'prints'
        assert pool.submit(read_cache.patience).result(10) is None  # nothing stays on the borrowed thread


def test_an_archived_piece_at_a_functions_address_is_no_overlap_in_the_export():
    from decompnet.rom.export import ExportError, _by_place, _symbol_lines
    net = SimpleNamespace(symbols=lambda project: SimpleNamespace(by_name={}))
    rows = [dict(name='piece', vram=0x80001000, size=8, rom_offset=0x100, gone_mark='joined'),
            dict(name='whole', vram=0x80001000, size=16, rom_offset=0x100, gone_mark=None),
            dict(name='alone', vram=0x80002000, size=8, rom_offset=0x1100, gone_mark='joined')]
    assert _symbol_lines(net, {'id': 1}, rows) == ['whole = 0x80001000; // type:func size:0x10',
                                                   'alone = 0x80002000; // type:func size:0x8']
    assert [_by_place(some)[0x80001000, 0x100]['name'] for some in (rows, rows[::-1])] == ['whole', 'whole']
    rows[0]['gone_mark'] = None
    with pytest.raises(ExportError, match='Overlapping function'):  # two functions of the build still are
        _symbol_lines(net, {'id': 1}, rows)


@pytest.mark.skipif(not shutil.which('node'), reason='needs node')
def test_a_page_error_without_a_message_says_which_kind_it_was():
    """A crash report said only "undefined": neither what failed nor whether it was a promise or an event."""
    script = (Path(linuxvm.__file__).parent / 'app/static/js/base.js').read_text(encoding='utf-8')
    start = script.index('window.addEventListener("error"')
    handlers = script[start:script.index('const TOAST_MS', start)]
    program = ('const on={}, said=[], window={addEventListener:(kind,run)=>{on[kind]=run}};'
               'const reportPageError=(...a)=>said.push(a), showPageError=()=>{};' + handlers +
               'on.error({target:window}); on.unhandledrejection({});'
               'on.error({target:window,message:"broken",filename:"http://x/a.js",lineno:1,colno:2});'
               'on.unhandledrejection({reason:new Error("refused")});'
               'console.log(JSON.stringify(said.map(a=>a.slice(0,2))));')
    done = subprocess.run(['node', '-e', program], capture_output=True, text=True, timeout=30)
    assert json.loads(done.stdout) == [
        ['An error event without a message', ''], ['A promise was rejected without a reason', 'a promise'],
        ['broken', 'http://x/a.js:1:2'], ['refused', 'a promise']], done.stderr


class _ChangedMeanwhile(dict):
    """A dict another thread adds to just as its oldest entry is looked up."""
    changes = 1

    def __iter__(self):
        if self.changes:
            self.changes -= 1
            raise RuntimeError('dictionary changed size during iteration')
        return super().__iter__()


def test_evidence_remembered_while_another_call_adds_its_own_still_answers():
    from decompnet.app import agent_evidence
    kept = _ChangedMeanwhile({n: {} for n in range(64)})
    net = SimpleNamespace(_baseline_evidence=kept)
    agent_evidence._remember_baseline(net, (1, 2), 'int f(void);', {'score': 3, 'rows': None})
    assert len(kept) == 64 and 0 not in kept and {'score': 3, 'rows': None} in kept.values()


def test_the_oldest_entry_taken_by_another_thread_is_no_error():
    class Taken(dict):
        def __iter__(self):
            oldest = next(super().__iter__())
            dict.pop(self, oldest)  # the other thread drops it first
            return iter([oldest])
    cache = Taken({n: n for n in range(5)})
    read_cache.drop_oldest(cache, 3)
    assert dict.keys(cache) == {2, 3, 4}


def test_a_source_header_check_waits_for_shared_metadata_as_its_job_does(monkeypatch):
    """Claiming the function gave up after the minute a plain read waits, and the job ended before it compiled."""
    from decompnet.app import prepared_evidence
    monkeypatch.setattr(read_cache, 'PATIENT_PAUSE', 0)
    misses = [read_cache.PATIENT_ATTEMPTS + 2]

    def prepare():
        if misses[0]:
            misses[0] -= 1
            raise ReadPending('Synthetic metadata is in flight')
        return frozenset()
    shared = read_cache.ReadCache()
    net = SimpleNamespace(permuter=SimpleNamespace(
        _hold=lambda agent, fn, **_: shared.get('nonexclusive-agent-ids', 1, prepare) == frozenset()))
    with read_cache.patient(attempts=read_cache.JOB_ATTEMPTS):
        assert prepared_evidence._claim(net, None, {'id': 1})


def test_polish_evidence_still_being_prepared_is_not_logged_as_a_fault(monkeypatch, caplog):
    """The evidence is optional: the function is claimed without it while another task builds the shared metadata."""
    from decompnet.app import polish_automation

    def pending(*_):
        raise ReadPending('Shared metadata is still being prepared. Try again shortly.')
    monkeypatch.setattr(polish_automation, 'brief', pending)
    with caplog.at_level(logging.INFO, logger='decompdecomp'):
        assert 'unavailable' in polish_automation.safe_brief(None, {}, {}, '')
    assert [r.levelno for r in caplog.records] == [logging.INFO]
    monkeypatch.setattr(polish_automation, 'brief', lambda *_: {}['gone'])  # a real fault still is one
    polish_automation.safe_brief(None, {}, {}, '')
    assert caplog.records[-1].levelno == logging.ERROR


@pytest.mark.parametrize('failing', ['venv', 'pip'])
def test_a_python_tool_that_uv_could_not_install_says_why(tmp_path, monkeypatch, failing):
    """The job's error was "uv failed (1)" alone: what uv said went to a console nobody sees."""
    import sys

    from decompnet.app.support import job_error
    run = subprocess.run

    def uv(argv, **options):
        code = f"import sys; sys.stderr.write('error: git refused'); sys.exit({int(argv[1] == failing)})"
        return run([sys.executable, '-c', code], **options)
    monkeypatch.setattr(toolchains, 'find_uv', lambda: 'uv')
    monkeypatch.setattr(toolchains.subprocess, 'run', uv)
    tool = SimpleNamespace(id='tool', name='Tool', git='', commit='', pip_extra=['toml==0.10.2'])
    with pytest.raises(subprocess.CalledProcessError) as failed:
        toolchains._install_python_env(tool, tmp_path, lambda *_: None)
    assert 'git refused' in job_error(failed.value)
