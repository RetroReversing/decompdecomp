"""Automatic match commits also run the repository build sync: when, how often, and what it records."""
import json
import shutil
import subprocess
import threading

import pytest

from decompnet.app import auto_repository_sync, match_commits, rebuildable_repository, repository_sync
from decompnet.app.engine import RomNetwork
from decompnet.network import NetworkError


@pytest.fixture
def project(tmp_path, monkeypatch):
    repository = tmp_path / 'repository'
    (repository / 'progress').mkdir(parents=True)
    for name in ('build.json', 'build.py', 'progress/decompdecomp.json'):
        (repository / name).write_text('{}')
    net = RomNetwork(tmp_path / 'app.db', tmp_path)
    cfg = {'kind': 'rom', 'platform': 'n64', 'rom': {'sha1': 'homemade'}, 'auto_commit_matches': True,
           'auto_commit_folder': str(repository)}
    with net.store.tx() as db:
        pid = db.execute('INSERT INTO projects(slug,name,root,config) VALUES(?,?,?,?)',
                         ('game', 'Homemade game', str(tmp_path / 'game'), json.dumps(cfg))).lastrowid
        db.execute("INSERT INTO functions(project_id,name,vram,size,n_insns,status,unit) "
                   "VALUES(?,'f',4096,4,1,'matched','')", (pid,))
    calls = []

    def run(net, slug, folder, log, *, commit_push=False, automatic=False):
        calls.append({'folder': folder, 'commit_push': commit_push, 'automatic': automatic})
        log('checking')
        return {'accepted': ['f'], 'skipped': [{'function': 'g', 'reason': 'differs'}], 'committed': 'abc123'}

    monkeypatch.setattr(repository_sync, 'run', run)
    return net, pid, repository, calls


def commit_job(net, pid, number, state='done', error=None):
    with net.store.tx() as db:
        fn = db.execute("SELECT id FROM functions WHERE project_id=?", (pid,)).fetchone()['id']
        db.execute("INSERT INTO auto_match_commits(id,project_id,function_id,attempt_id,created_at,notes_after,snapshot,"
                   "state,error) VALUES(?,?,?,?,0,0,'{}',?,?)", (f'job{number}', pid, fn, number, state, error))


def test_syncs_after_new_committed_matches_then_waits_for_the_next(project):
    net, pid, repository, calls = project
    # The first sync catches the build up with every match made before automatic commits were on.
    assert auto_repository_sync.process(net, 'game')['accepted'] == ['f']
    assert calls == [{'folder': str(repository), 'commit_push': True, 'automatic': True}]
    assert auto_repository_sync.process(net, 'game') is None  # (no new match since)
    commit_job(net, pid, 1)
    assert auto_repository_sync.process(net, 'game') is None  # (within the hour)
    state = auto_repository_sync.status(net, net.project_row('game'))
    assert auto_repository_sync.due(net, 'game', now=state['last_run'] + auto_repository_sync.INTERVAL) == repository
    net._update_cfg('game', lambda cfg: cfg['auto_repository_sync'].update(last_run=0))
    assert auto_repository_sync.process(net, 'game')['accepted'] == ['f'] and len(calls) == 2
    state = auto_repository_sync.status(net, net.project_row('game'))
    assert (state['accepted'], state['skipped'], state['last_commit'], state['error']) == (1, 1, 'abc123', '')
    # Nothing new: no rebuild, however long it has been.
    assert auto_repository_sync.due(net, 'game', now=state['last_run'] + 10 * auto_repository_sync.INTERVAL) is None


def test_at_most_hourly_and_never_while_matches_wait_to_be_committed(project):
    net, pid, repository, calls = project
    auto_repository_sync.process(net, 'game')
    commit_job(net, pid, 1)
    last = auto_repository_sync.status(net, net.project_row('game'))['last_run']
    assert auto_repository_sync.due(net, 'game', now=last + 60) is None
    assert auto_repository_sync.due(net, 'game', now=last + auto_repository_sync.INTERVAL) == repository
    commit_job(net, pid, 2, state='pending')
    assert auto_repository_sync.due(net, 'game', now=last + auto_repository_sync.INTERVAL) is None
    with net.store.tx() as db:  # (a stuck job, with an error, must not hold the build back)
        db.execute("UPDATE auto_match_commits SET error='needs review' WHERE id='job2'")
    assert auto_repository_sync.due(net, 'game', now=last + auto_repository_sync.INTERVAL) == repository


def test_only_full_repositories_with_automatic_commits_on(project):
    net, pid, repository, calls = project
    (repository / 'build.py').unlink()  # (a progress-only checkout has no build to sync)
    assert auto_repository_sync.due(net, 'game') is None
    (repository / 'build.py').write_text('{}')
    net._update_cfg('game', lambda cfg: cfg.update(auto_commit_matches=False))
    assert auto_repository_sync.due(net, 'game') is None
    assert calls == []


def test_failure_is_shown_and_retried_an_hour_later(project, monkeypatch):
    net, pid, repository, calls = project

    def failing(*args, **kwargs):
        raise NetworkError('Commit or move the checkout’s existing changes (1 path) before syncing.')

    monkeypatch.setattr(repository_sync, 'run', failing)
    assert auto_repository_sync.process(net, 'game') is None
    state = auto_repository_sync.status(net, net.project_row('game'))
    assert 'existing changes' in state['error'] and state['phase'] == ''
    assert net.cfg(net.project_row('game'))['auto_repository_sync'].get('synced_matches') is None  # (still to sync)
    assert auto_repository_sync.due(net, 'game', now=state['last_run'] + 60) is None
    assert auto_repository_sync.due(net, 'game', now=state['last_run'] + auto_repository_sync.INTERVAL) == repository


def test_stop_pauses_until_automatic_commits_are_turned_on_again(project, monkeypatch):
    net, pid, repository, calls = project
    auto_repository_sync.pause(net, 'game')
    assert auto_repository_sync.due(net, 'game') is None
    monkeypatch.setattr(match_commits, 'checkout_settings', lambda net, slug, folder: (repository, 'refs/heads/main'))
    match_commits.configure(net, 'game', True, str(repository))
    assert auto_repository_sync.due(net, 'game') == repository
    assert match_commits.status(net, net.project_row('game'))['repository_sync']['paused'] is False


def test_by_hand_runs_whenever_asked_and_records_its_outcome(project):
    net, pid, repository, calls = project
    auto_repository_sync.process(net, 'game')  # (just ran: not due for an hour)
    lines = []
    result = auto_repository_sync.sync_now(net, 'game', log=lines.append)
    assert result['committed'] == 'abc123' and lines == ['checking'] and len(calls) == 2
    assert calls[-1] == {'folder': str(repository), 'commit_push': True, 'automatic': True}
    assert auto_repository_sync.status(net, net.project_row('game'))['last_commit'] == 'abc123'


def test_by_hand_finds_the_last_synced_checkout_and_says_why_it_cannot(project, tmp_path, monkeypatch):
    net, pid, repository, calls = project
    net._update_cfg('game', lambda cfg: cfg.update(auto_commit_folder=None, repository_sync_folder=str(repository)))
    assert auto_repository_sync.folder(net, 'game') == repository
    with pytest.raises(NetworkError, match='not a full rebuildable repository'):
        auto_repository_sync.folder(net, 'game', str(tmp_path))
    net._update_cfg('game', lambda cfg: cfg.update(repository_sync_folder=None))
    with pytest.raises(NetworkError, match='--folder'):
        auto_repository_sync.folder(net, 'game')

    def failing(*args, **kwargs):
        raise NetworkError('Commit or move the checkout’s existing changes (1 path) before syncing.')

    monkeypatch.setattr(repository_sync, 'run', failing)
    with pytest.raises(NetworkError, match='existing changes'):
        auto_repository_sync.sync_now(net, 'game', str(repository), log=lambda line: None)
    assert 'existing changes' in auto_repository_sync.status(net, net.project_row('game'))['error']


def test_status_shows_when_the_build_is_behind_the_matches(project):
    net, pid, repository, calls = project
    assert 'in_c' not in auto_repository_sync.status(net, net.project_row('game'))  # (no functions in its build.json)
    (repository / 'build.json').write_text(json.dumps({'functions': [{'name': 'f'}, {'name': 'g'}]}))
    state = auto_repository_sync.status(net, net.project_row('game'))
    assert (state['in_c'], state['matched']) == (0, 1)
    (repository / 'build.json').write_text(json.dumps({'functions': [{'name': 'f', 'c': 'src/f.c'}, {'name': 'g'}]}))
    assert auto_repository_sync.status(net, net.project_row('game'))['in_c'] == 1


def test_a_scheduled_sync_never_follows_one_by_hand_that_left_nothing_to_do(project, monkeypatch):
    net, _, repository, calls = project
    run, started, release = repository_sync.run, threading.Event(), threading.Event()

    def slow(*args, **kwargs):
        started.set()
        release.wait(10)
        return run(*args, **kwargs)

    monkeypatch.setattr(repository_sync, 'run', slow)
    by_hand = threading.Thread(target=auto_repository_sync.sync_now, args=(net, 'game'),
                               kwargs={'log': lambda line: None})
    by_hand.start()
    try:
        assert started.wait(10) and auto_repository_sync.running('game')
        assert auto_repository_sync.due(net, 'game') == repository  # (nothing recorded yet)
        scheduled = threading.Thread(target=auto_repository_sync.process, args=(net, 'game'))
        scheduled.start()
        scheduled.join(10)
        assert not scheduled.is_alive() and not calls  # (it returned instead of queueing)
    finally:
        release.set()
        by_hand.join(10)
    assert len(calls) == 1 and not auto_repository_sync.running('game')
    assert auto_repository_sync.process(net, 'game') is None and len(calls) == 1


def test_a_failed_sync_no_longer_counts_as_running(project, monkeypatch):
    net, _, _, _ = project

    def broken(*args, **kwargs):
        raise RuntimeError('unexpected')

    monkeypatch.setattr(repository_sync, 'run', broken)
    for sync in (auto_repository_sync.process, auto_repository_sync.sync_now):
        with pytest.raises(RuntimeError):
            sync(net, 'game')
        assert not auto_repository_sync.running('game')


def test_a_project_saving_into_its_own_repository_needs_no_folder_chosen(project):
    """A game whose matches were committed into its own repository never had its build or ByteMatch report synced:
    no automatic-commit or sync folder had been recorded."""
    import subprocess
    net, pid, repository, calls = project
    subprocess.run(['git', 'init', '-q', str(repository)], check=True)
    net._update_cfg('game', lambda cfg: cfg.update(auto_commit_folder=None, repository_sync_folder=None,
                                                   progress_folder=str(repository / 'progress')))
    assert auto_repository_sync.due(net, 'game') == repository
    assert auto_repository_sync.folder(net, 'game') == repository
    assert auto_repository_sync.process(net, 'game')['accepted'] == ['f']
    assert calls[-1]['folder'] == str(repository)
    # A progress folder in no repository still has nothing to sync.
    net._update_cfg('game', lambda cfg: cfg.update(progress_folder=None))
    assert auto_repository_sync.due(net, 'game', now=1e12) is None


def test_a_rebuildable_repository_inside_the_project_folder_is_found(project, tmp_path):
    import shutil
    import subprocess
    net, pid, repository, calls = project
    inside = tmp_path / 'game' / 'source'
    shutil.copytree(repository, inside)
    subprocess.run(['git', 'init', '-q', str(inside)], check=True)
    net._update_cfg('game', lambda cfg: cfg.update(auto_commit_folder=None, repository_sync_folder=None))
    assert auto_repository_sync.due(net, 'game') == inside
    # Two candidates: the user picks one.
    shutil.copytree(inside, tmp_path / 'game' / 'other')
    assert auto_repository_sync.due(net, 'game') is None


def test_a_rename_or_a_new_folder_is_synced_without_a_new_match(project):
    net, pid, repository, calls = project
    auto_repository_sync.process(net, 'game')
    later = auto_repository_sync.status(net, net.project_row('game'))['last_run'] + auto_repository_sync.INTERVAL
    assert auto_repository_sync.due(net, 'game', now=later) is None
    with net.store.tx() as db:
        db.execute("UPDATE functions SET source_folder='audio/sfx'")
    assert auto_repository_sync.due(net, 'game', now=later) == repository
    assert auto_repository_sync.due(net, 'game', now=later - 60) is None  # (still at most hourly)


@pytest.mark.parametrize('platform, name, folder, c, behind', [
    ('n64', 'f', None, 'src/main/f.c', 0),
    ('n64', 'func_1000', None, 'src/main/func_1000.c', 1),  # renamed since the export
    ('n64', 'f', 'audio', 'src/main/f.c', 0),  # (the sync itself moves an N64 file)
    ('gba', 'f', 'audio', 'src/f.c', 1),
    ('gba', 'f', 'audio', 'src/audio/f.c', 0),
    ('gba', 'f', None, None, 1),  # a match the build has only as assembly
])
def test_what_only_a_new_export_can_bring_up_to_date(project, platform, name, folder, c, behind):
    net, pid, repository, calls = project
    source = 'void f(void) {}'
    net._update_cfg('game', lambda cfg: cfg.update(platform=platform))
    with net.store.tx() as db:
        db.execute('UPDATE functions SET matched_source=?,source_folder=?,rom_offset=0', (source, folder))
    entry = {'name': name, 'vram': 4096, 'rom': 0, 'seg': 'main', **({'c': c} if c else {})}
    (repository / 'build.json').write_text(json.dumps({'functions': [entry]}))
    if c:
        (repository / c).parent.mkdir(parents=True, exist_ok=True)
        (repository / c).write_text('#include "common.h"\n\n' + source + '\n')
    owned = {c: 'digest'} if c else {}
    (repository / repository_sync.STATE).write_text(json.dumps({'owned': owned}))
    assert rebuildable_repository.layout_behind(net, 'game', repository) == behind
    if c:  # C written by hand stays where its author put it
        (repository / repository_sync.STATE).write_text(json.dumps({'owned': {}}))
        assert rebuildable_repository.layout_behind(net, 'game', repository) == 0


def test_a_sync_commits_the_save_without_the_copies_the_build_now_holds(project, monkeypatch):
    """The sync's commit had only build files: the repository showed each new match in src/ and in progress/src/."""
    from decompnet.app import saves
    net, pid, repository, calls = project
    source = 'void f(void) {}'
    git = lambda *args: subprocess.run(
        ['git', '-C', str(repository), '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', *args],
        check=True, capture_output=True, text=True).stdout
    with net.store.tx() as db:
        db.execute("INSERT INTO context_versions(project_id,version,header,created_at,unit) VALUES(?,1,'',0,'')", (pid,))
        db.execute('UPDATE functions SET matched_source=?,rom_offset=0', (source,))
    (repository / 'build.json').write_text(json.dumps({'functions': [{'name': 'f', 'vram': 4096, 'rom': 0, 'seg': 'main'}]}))
    net.progress.sync('game', force=True)
    shutil.rmtree(repository / 'progress')
    shutil.copytree(saves.default_folder(net, 'game'), repository / 'progress')
    net._update_cfg('game', lambda cfg: cfg.update(progress_folder=str(repository / 'progress')))
    net.progress.sync('game', force=True)
    git('init', '-q')
    git('config', 'user.name', 'T')
    git('config', 'user.email', 't@example.invalid')
    git('add', '.')
    git('commit', '-qm', 'first')
    assert 'progress/src/f.c' in git('ls-files')
    assert auto_repository_sync.drop_copies(net, 'game', repository, lambda line: None) is None
    (repository / 'src/main').mkdir(parents=True)
    (repository / 'src/main/f.c').write_text('#include "common.h"\n\n' + source + '\n')
    git('add', 'src')
    git('commit', '-qm', 'sync')
    lines = []
    assert auto_repository_sync.drop_copies(net, 'game', repository, lines.append), lines
    assert 'progress/src/f.c' not in git('ls-files') and 'src/main/f.c' in git('ls-files')
    assert not (repository / 'progress/src/f.c').exists()
    assert auto_repository_sync.drop_copies(net, 'game', repository, lines.append) is None


@pytest.mark.parametrize('now', ['repairDirs', 'func_1000'])
def test_c_written_by_hand_follows_its_functions_new_name(project, monkeypatch, tmp_path, now):
    """The other files of the new build call the function by the name it has now: the old one didn't link."""
    from decompnet.app import repository_git, repository_sync_build
    net, pid, repository, calls = project
    path = 'src/main/func_1000.c'
    source = b'/* func_1000, caf\xe9 */\r\nint func_1000(int n) { return n ? func_1000(n - 1) : func_2000("func_1000"); }\r\n'
    manifest = {'name': 'func_1000', 'vram': 4096, 'rom': 0, 'seg': 'main', 'c': path, 'own': {'table': 4},
                'entry_only': True}
    table, moved, other, wide = ({'rom_start': rom, 'rom_end': rom + size, 'vram': vram} for rom, size, vram in (
        (0x100, 16, 0x5000), (0x200, 16, 0x6000), (0x300, 16, 0x6008), (0x2F8, 8 + 64, 0x6000)))
    (repository / 'build.json').write_text(json.dumps({'functions': [manifest], 'data_mappings': [table, moved, wide, other]}))
    (repository / path).parent.mkdir(parents=True, exist_ok=True)
    (repository / path).write_bytes(source)
    git = lambda *args: subprocess.run(
        ['git', '-C', str(repository), '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', *args],
        check=True, capture_output=True)
    git('init', '-q')
    git('add', '.')
    git('commit', '-qm', 'first')
    stage = tmp_path / 'stage'
    stage.mkdir()
    (stage / 'build.json').write_text(json.dumps({
        'functions': [{'name': now, 'vram': 4096, 'rom': 0, 'seg': 'main'}], 'data_mappings': [other]}))
    kept = []

    def export(net, slug, root, record, hashes, log, carry):
        kept.extend(carry(stage))
        return set()

    monkeypatch.setattr(rebuildable_repository, '_export_again', export)
    monkeypatch.setattr(repository_sync, 'command', lambda *args: (0, ''))
    monkeypatch.setattr(repository_sync_build, 'verify_image', lambda *args: None)
    monkeypatch.setattr(repository_git, 'commit_files', lambda *args: 'commit')
    assert rebuildable_repository.reexport(net, 'game', repository, lambda line: None) == 'commit'
    assert kept == [path]
    assert (stage / path).read_bytes() == source.replace(b'int func_1000', b'int ' + now.encode()).replace(
        b'n ? func_1000', b'n ? ' + now.encode())
    built = json.loads((stage / 'build.json').read_text())
    assert built['data_mappings'] == [other, table, wide]  # (not one that puts the same memory elsewhere)
    assert built['functions'] == [
        {'name': now, 'vram': 4096, 'rom': 0, 'seg': 'main', 'c': path, 'own': {'table': 4},
         'entry_only': True}]


def test_matches_a_new_export_cannot_take_do_not_have_every_sync_export_again(project, monkeypatch):
    net, pid, repository, calls = project
    from decompnet.app import rebuildable_repository
    counts, exports, lines = [3], [], []

    def reexport(*args):
        exports.append(1)
        counts[0] = 1  # one match's C doesn't fit the exported build
        return 'abc'
    monkeypatch.setattr(rebuildable_repository, 'full', lambda root: True)
    monkeypatch.setattr(rebuildable_repository, 'behind', lambda *args: counts[0])
    monkeypatch.setattr(rebuildable_repository, 'reexport', reexport)
    auto_repository_sync.export_behind(net, 'game', repository, lines.append)
    auto_repository_sync.export_behind(net, 'game', repository, lines.append)
    assert len(exports) == 1
    counts[0] = 2  # a new match
    auto_repository_sync.export_behind(net, 'game', repository, lines.append)
    assert len(exports) == 2
