"""Automatic match commits also keep a full repository's build current.

Automatic match commits save each match in progress/ only. The repository's own build (src/, build.json) and its
ByteMatch report advance through the repository sync, which checks every new match with `build.py check` and
rebuilds the whole image. In a full rebuildable repository with automatic match commits on, that sync runs here:
after new matches were committed, at most once an hour (a rebuild takes minutes), committing locally only. Automatic
pushing (auto_push), when on, pushes those commits and the ByteMatch report with them.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from ..network import NetworkError
from ..rom.export import ExportError
from . import auto_push, build_copies, build_tools, rebuildable_repository, repository_operations, repository_sync

INTERVAL = 3600
SETTING = 'auto_repository_sync'
_LOCK = threading.Lock()
_RUNNING = Counter()  # this sync's runs by project, scheduled or by hand, including those queued for the repository


def _own_checkout(net, slug):
    """The full rebuildable repository of the project's own, or None: the one its progress is saved into, else one
    Git checkout directly inside its folder (the rebuildable export of an N64 game lives in `<project>/source`). A
    project needs no folder chosen to get its build and ByteMatch report kept current: a game whose folder settings
    were empty never had its build synced, though its matches were committed there."""
    try:
        from . import repository_setup, saves
        root = repository_setup.root_at(saves.default_folder(net, slug).resolve())
    except (NetworkError, OSError):
        root = None
    if root is not None and rebuildable_repository.full(Path(root)):
        return Path(root)
    proj = net.project_row(slug)
    folder = Path(proj['root']) if proj is not None and proj['root'] else None
    try:
        inside = sorted(path for path in folder.iterdir() if (path/'.git').exists()) if folder and folder.is_dir() else []
    except OSError:
        return None
    full = [path for path in inside if rebuildable_repository.full(path)]
    return full[0] if len(full) == 1 else None  # (two: which one is the user's to choose)


def checkout(net, slug, cfg):
    """The checkout the build sync works in: automatic match commits', the last repository sync's, else the
    project's own repository."""
    name = cfg.get('auto_commit_folder') or cfg.get('repository_sync_folder')
    return Path(name).expanduser() if name else _own_checkout(net, slug)


def _state(cfg):
    return cfg.get(SETTING) if isinstance(cfg.get(SETTING), dict) else {}


def status(net, proj):
    cfg = net.cfg(proj)
    state = _state(cfg)
    result = {key: state.get(key, default) for key, default in
              (('paused', False), ('phase', ''), ('error', ''), ('last_run', 0), ('last_commit', ''),
               ('accepted', 0), ('skipped', 0))}
    # The saved matches and the build's C are different files: show when the build is behind.
    root = checkout(net, proj['slug'], cfg)
    if root and rebuildable_repository.full(Path(root)) and (count := build_tools.in_c(root)) is not None:
        matched = net.project_store(proj['id']).one(
            "SELECT COUNT(*) n FROM functions WHERE project_id=? AND status='matched'", proj['id'])['n']
        result.update(in_c=count, matched=matched)
    return result


def _update(net, slug, **values):
    # Local Git bookkeeping like auto_push's: not a game setting, so it must not trigger a resync or recheck.
    def apply(cfg):
        cfg[SETTING] = {**_state(cfg), **values}

    auto_push._change(net, slug, apply)


def pause(net, slug):
    """Stop from the work panel: matches keep being committed; the build sync waits until automatic commits are
    turned on again."""
    _update(net, slug, paused=True, phase='')


def resume(net, slug):
    _update(net, slug, paused=False, error='')


def committed_matches(store, project_id) -> int:
    return store.one("SELECT COUNT(*) n FROM auto_match_commits WHERE project_id=? AND state='done'", project_id)['n']


def layout(net, slug):
    """Names the matches' names and source folders, to tell whether any changed since the last sync."""
    rows = net.project_store(slug).all(
        "SELECT name, source_folder FROM functions WHERE project_id=? AND status='matched' ORDER BY id",
        net.project_row(slug)['id'])
    return hashlib.sha256(json.dumps([[r['name'], r['source_folder']] for r in rows]).encode()).hexdigest()


def due(net, slug, now=None):
    """The checkout to sync, or None: automatic match commits on, bound to a full rebuildable repository, new
    matches committed, renamed or filed in a folder since the last sync (or an older build.py to update), none still waiting to be committed, and an hour since the last run."""
    store = net.project_store(slug)
    proj = store.one('SELECT * FROM projects WHERE slug=?', slug)
    if proj is None or not net.is_rom(proj):
        return None
    cfg = net.cfg(proj)
    state = _state(cfg)
    if not cfg.get('auto_commit_matches') or state.get('paused'):
        return None
    root = checkout(net, slug, cfg)
    if root is None or not rebuildable_repository.full(root):
        return None
    if (now or time.time()) - state.get('last_run', 0) < INTERVAL:
        return None
    if (committed_matches(store, proj['id']) == state.get('synced_matches')
            and layout(net, slug) == state.get('synced_layout')
            and (state.get('build_tools') == build_tools.version() or not build_tools.outdated(root))):
        return None
    waiting = store.one("SELECT COUNT(*) n FROM auto_match_commits WHERE project_id=? AND state='pending' "
                        "AND error IS NULL", proj['id'])['n']
    if waiting:
        return None  # (they commit within seconds; one sync then covers them too)
    return root


class _Log:
    """repository_sync's log: messages to the app log, the phase to the status, and the worker's cancel check."""

    def __init__(self, net, slug, output, check_cancel):
        self.net, self.slug, self.output, self.check_cancel = net, slug, output, check_cancel
        self.phase = None

    def __call__(self, message):
        self.output(f'{self.slug}: {message}')

    def progress(self, value):
        # (called once per checked function: only a new phase is written)
        if isinstance(value, dict) and value.get('phase') and value['phase'] != self.phase:
            self.phase = value['phase']
            _update(self.net, self.slug, phase=self.phase)


def running(slug):
    with _LOCK:
        return _RUNNING[slug] > 0


@contextmanager
def _run(slug, *, alone=False):
    """Count one run until its outcome is recorded. `alone`: refuse (yield False) while the project has another."""
    with _LOCK:
        started = not (alone and _RUNNING[slug])
        _RUNNING[slug] += started
    try:
        yield started
    finally:
        with _LOCK:
            _RUNNING[slug] -= started


def process(net, slug, output=lambda message: None, check_cancel=lambda: None):
    # Never queued behind a sync started by hand: that one may leave nothing to do. `due` is checked only once no
    # other run is left to record its outcome, so the next check sees it.
    with _run(slug, alone=True) as started:
        root = due(net, slug) if started else None
        if root is None:
            return None
        try:
            return _sync(net, slug, root, output, check_cancel)
        except NetworkError:
            return None


def folder(net, slug, chosen=''):
    """The full rebuildable checkout to sync: the one chosen, else automatic match commits', else the last
    repository sync's, else the project's own repository."""
    proj = net.project_row(slug)
    if not net.is_rom(proj):
        raise NetworkError('This project already works in its checkout. Commit its source there; no build sync is needed.')
    cfg = net.cfg(proj)
    root = Path(chosen).expanduser() if chosen else checkout(net, slug, cfg)
    if root is None:
        raise NetworkError('Choose the rebuildable repository checkout to sync (--folder).')
    if not rebuildable_repository.full(root):
        raise NetworkError(f'{root} is not a full rebuildable repository (build.json, build.py and progress/).')
    return root


def sync_now(net, slug, chosen='', log=print):
    """`decomp sync`: the automatic build sync, started by hand whatever is due: progress/ never blocks it, only
    a local commit is made, and its outcome shows in the automatic commits' status like a scheduled run's."""
    root = folder(net, slug, chosen)
    with _run(slug):
        return _sync(net, slug, root, log, getattr(log, 'check_cancel', None) or (lambda: None), echo=log)


def _sync(net, slug, root, output, check_cancel, echo=None):
    store = net.project_store(slug)
    proj = store.one('SELECT * FROM projects WHERE slug=?', slug)
    matches, names = committed_matches(store, proj['id']), layout(net, slug)
    _update(net, slug, phase='Checking new matches in the repository build…', error='')
    log = _Log(net, slug, output, check_cancel)
    if echo is not None:  # (by hand: the job's own log shows each message as it is, and follows its progress)
        log = _Echo(log, echo)
    reexported = None
    try:
        # (a failed export is tried again only once there are new matches: each one takes minutes)
        state = _state(net.cfg(proj))
        if (state.get('reexport_failed') not in (matches, [matches, names])
                and rebuildable_repository.behind(net, slug, root) > state.get('reexport_left', 0)):
            # Matches whose function the app split, moved, renamed or (some consoles) filed in a folder have no place
            # of their own in the build until it is exported again.
            _update(net, slug, phase='Exporting the build again with the current functions, names and folders…')
            try:
                reexported = _reexport(net, slug, root, log)
            except (NetworkError, ExportError) as error:
                _update(net, slug, reexport_failed=[matches, names])
                log(f'Kept the build as it is; matches with new boundaries, names or folders wait for the next sync. {error}')
        result = repository_sync.run(net, slug, str(root), log, commit_push=True, automatic=True)
        if reexported and not result.get('committed'):
            result = {**result, 'committed': reexported}
        if tidied := drop_copies(net, slug, root, log):
            result = {**result, 'committed': tidied}
    except repository_operations.Yielded:
        _update(net, slug, phase='', error='')  # still due (synced_matches unchanged): the next run picks it up
        raise
    except (NetworkError, OSError, ValueError, KeyError) as error:
        message = (str(error) if isinstance(error, NetworkError) else
                   'The repository sync could not read this checkout. Check its files and Git setup.')
        _update(net, slug, phase='', last_run=time.time(), error=message)
        raise NetworkError(message) from None
    _update(net, slug, phase='', error='', last_run=time.time(), synced_matches=matches, synced_layout=names,
            build_tools=build_tools.version(),
            accepted=len(result['accepted']), skipped=len(result['skipped']),
            **({'last_commit': result['committed']} if result.get('committed') else {}))
    return result


def drop_copies(net, slug, root, log):
    """Commit the progress save without the C the build now holds. The sync's own commit has only build files, so the
    repository showed each match twice, in src/ and progress/src/, until some later progress commit. The new commit,
    or None when there was nothing to drop (or the save can't be committed now: the next sync tries again)."""
    from . import repository_setup, saves
    root = Path(root).resolve()
    try:
        folder = saves.default_folder(net, slug).resolve()
        if folder != root/'progress':
            return None
        held = build_copies.in_build(net, net.project_row(slug)['id'], root)
        tracked = set(repository_sync.git(root, 'ls-files', '-z', '--', 'progress/src').decode().split('\0'))
        copies = sum('progress/src/' + saves._source_file(name) in tracked for name in held)
        if not copies:
            return None
        check = getattr(log, 'check_cancel', None) or (lambda: None)
        with repository_operations.push(root, slug, log, check, label='Removing saved copies of matches in the build',
                                        background=True) as output:
            commit = repository_setup.checkpoint(net, slug, root, folder, output,
                                                 message=f'Keep {copies:,} matched function{"s" * (copies != 1)} in src/ only')
        log(f'progress/src/ no longer repeats {copies:,} function(s) the build has in src/.')
        return commit
    except repository_operations.Yielded:
        raise
    except (NetworkError, OSError, ValueError) as error:
        log(f'The build is up to date; its matches keep a copy in progress/src/ for now. {error}')
        return None


def _reexport(net, slug, root, log):
    """Export the build again, and remember how many matches it couldn't take (C that doesn't fit the exported build
    stays assembly there): they'd look behind to every later sync, and each would export the build again for minutes."""
    committed = rebuildable_repository.reexport(net, slug, root, log)
    _update(net, slug, reexport_left=rebuildable_repository.behind(net, slug, root))
    return committed


def export_behind(net, slug, root, log):
    """A user's own sync and push: export the build again first when only that can bring it up to date. A failed export
    is said and the sync goes on with the build as it is."""
    root = Path(root).expanduser()
    if not net.is_rom(net.project_row(slug)) or not rebuildable_repository.full(root):
        return
    if rebuildable_repository.behind(net, slug, root) <= _state(net.cfg(net.project_row(slug))).get('reexport_left', 0):
        return
    log('Exporting the build again with the current functions, names and folders…')
    try:
        _reexport(net, slug, root, log)
    except (NetworkError, ExportError) as error:
        log(f'Kept the build as it is. {error}')


class _Echo:
    """A hand-started sync's log: lines to the job, phases to both the job and the automatic status."""

    def __init__(self, status, job):
        self.status, self.job = status, job
        self.check_cancel = status.check_cancel

    def __call__(self, message):
        self.job(message)

    def progress(self, value):
        self.status.progress(value)
        if callable(getattr(self.job, 'progress', None)):
            self.job.progress(value)
