#!/usr/bin/env python3
"""Run Autopilot one project at a time (or --parallel N at once), resuming after app restarts.

Progress is stored in HOME/.decomp/autopilot-batch.json. A completed run starts
again next time. Use --progress-file for independent project selections.
Ctrl-C requests cancellation of every Autopilot started by this script.

A project that fails (its Autopilot stopped, the app refused it) doesn't stop the
batch: it goes to the end of the queue for one more try, and a second failure
skips it for this pass. The skipped projects and why are listed at the end and
kept in the progress file. (While the app can't be reached the script waits for
it instead: that isn't a project's failure.)

A project the app stopped because it reached its memory ceiling (app/deep_memory.py)
didn't fail either. It goes to the end of the queue, and until there is room for
all of them again projects run one at a time, each starting once the app has room
for another worker (or after ten minutes, room or not). Only a project stopped for
memory four times is skipped for the pass.

Each finished project's results are added to the pass's totals (kept in the
progress file, so a resumed pass keeps counting) and printed at the end, or
when the batch stops, with how long the run took (and the whole pass, when it
took several runs).

Only one batch runs per progress file: one started while another runs (a daily
schedule that comes round before yesterday's pass ended) says so and exits.

--parallel runs that many projects at once. They share the one app process (its
Python interpreter lock, its compile slots), so two projects finish sooner than
one after the other only while each leaves the processor idle part of the time:
waiting for compilers or builds rather than computing in the app.
"""
import argparse
import fcntl
import json
import sys
import threading
import time
from pathlib import Path

from cross_game_all import project_path
from project_batch import App, Reconnected, default_home, queue, save

PRINT_EVERY = 30  # seconds between lines within one phase, so a long run over hundreds of projects stays readable

MEMORY_STOP = 'of memory, over its limit of'  # in the reason the app gives (deep_memory.check, status `no_drafts`)
MEMORY_TRIES = 4  # times one project may be stopped for memory before it is skipped for the pass
ROOM_BYTES = 1 << 30  # what one worker needs: those the ceiling stopped on a 16 GB Mac used 0.5-1 GB
ROOM_POLL = 15  # seconds between looks at the app's memory
ROOM_WAIT = 600  # the longest wait for room: agents may hold the memory all night, and one project may still fit


class MemoryStopped(RuntimeError):
    """The app ended this project's Autopilot because it reached its memory ceiling."""


def headroom(home):
    """Bytes the app has left below its memory ceiling, or None when that can't be told."""
    try:
        from decompnet.app import deep_memory
        return deep_memory.headroom(json.loads((Path(home) / '.decomp' / 'server.json').read_text())['pid'])
    except Exception:  # noqa: BLE001 - only a hint: without it the wait is ROOM_WAIT
        return None


class Room:
    """How many projects may run at once: all of `count`, until the app stops one for memory. Then one at a time,
    each once there is room for it, until a project finishes and there is room for all of them.

    A run lost 58 of 79 projects without this: two at a time went straight back into a full app, and each was
    skipped after its second stop."""

    def __init__(self, count, measure):
        self.count, self.measure = count, measure
        self.tight = False
        self._since = self._looked = None

    @property
    def limit(self):
        return 1 if self.tight else self.count

    def stopped(self):
        self.tight, self._since = True, None

    def finished(self):
        if self.tight:
            free = self.measure()
            if free is not None and free >= ROOM_BYTES * self.count:
                self.tight = False
                if self.count > 1:
                    print(f'Memory: room again, running up to {self.count} projects at once.', flush=True)

    def ready(self):
        """Whether the next project may start now. Doesn't wait: ask again."""
        if not self.tight:
            return True
        now = time.monotonic()
        if self._since is None:
            self._since, self._looked = now, None
            print('Memory: the app is near its limit; one project at a time, waiting for room.', flush=True)
        if now - self._since < ROOM_WAIT:
            if self._looked is not None and now - self._looked < ROOM_POLL:
                return False
            self._looked = now
            free = self.measure()
            if free is None or free < ROOM_BYTES:
                return False
        self._since = None
        return True


def read_status(app, slug):
    overview = app.request(project_path(slug))
    return overview.get('autopilot') or {}, overview.get('twins') or {}


def _count(value):
    return f'{value or 0:,}'


def describe(status, twins=None):
    """One line of what Autopilot is doing now, with the counter of its current phase.

    Only the drafts phase fills tried/total: the phases before it (preparing a fork's candidates, the twins pass) and
    after it (repairing saved C) keep their own counters, which printed as a frozen "0/0 tried".
    """
    twins = twins or {}
    phase = status.get('phase') or status.get('state') or 'starting'
    if status.get('paused_for_search'):
        return 'paused: waiting for a cross-game search to end'
    if phase == 'queued':
        return "queued: other games' Autopilots are running"
    if phase == 'preparing':
        current = status.get('candidate_current')
        return f"preparing: {_count(status.get('candidate_units'))} units prepared" + (f' ({current})' if current else '')
    if phase == 'twins':
        progress = twins.get('progress') or {}
        line = f"twins: {_count(twins.get('matched'))} matched from reused C"
        if progress.get('total'):
            line += f", {_count(progress.get('done'))}/{_count(progress['total'])} {progress.get('phase') or 'checked'}"
        elif progress.get('phase'):
            line += f", {progress['phase']}"
        return line
    if phase == 'repairs':
        return (f"repairs: {_count(status.get('repair_done'))}/{_count(status.get('repair_total'))} saved C checked, "
                f"{_count(status.get('repair_matched'))} matched")
    if phase == 'profiles':
        return (f"other profiles: {_count(status.get('profiles_done'))}/{_count(status.get('profiles_total'))} tried, "
                f"{_count(status.get('profiles_matched'))} matched")
    if phase == 'drafts':
        near = f", {_count(status['near'])} 90%+" if status.get('near') else ''
        return f"drafts: {_count(status.get('tried'))}/{_count(status.get('total'))} tried, {_count(status.get('matched'))} matched{near}"
    return f'{phase}: {finished(status)}'


def finished(status):
    parts = [f"{_count(status.get('matched'))} matched"]
    if status.get('twins'):
        parts.append(f"{_count(status['twins'])} from reused C")
    if status.get('tried'):
        parts.append(f"{_count(status['tried'])} drafts tried")
    if status.get('repair_done'):
        parts.append(f"{_count(status['repair_done'])} saved C repairs checked")
    if status.get('profiles_done'):
        parts.append(f"{_count(status['profiles_done'])} tried under other profiles")
    return ', '.join(parts)


def run_project(app, slug, interval=5, *, label='', stop=None):
    """Run (or follow) Autopilot on one project until it finishes. With `stop` (another thread's Ctrl-C) set, the
    Autopilot this started is stopped, as Ctrl-C does in the main thread. `label` begins each line it prints."""
    # Whether the run going on is one this started: `asked` while a start's answer is outstanding, then told by its
    # started_at. It outlives a lost connection (the app may never have restarted): forgetting it there left a project
    # running after Ctrl-C had stopped all the others.
    owned, asked, mine = False, False, None
    try:
        while True:
            try:
                status, twins = read_status(app, slug)
                if status.get('state') == 'running' or status.get('paused_for_search'):
                    owned = asked or owned and status.get('started_at') == mine
                    asked = False
                else:
                    previous = status.get('started_at')
                    owned, asked = False, True
                    status = app.request('/api/autopilot', {'slug': slug, 'action': 'start'}).get('autopilot') or {}
                    if status.get('state') != 'running' and (not status.get('started_at') or status.get('started_at') == previous):
                        raise RuntimeError('Autopilot did not start; check for an active cross-game search.')
                    owned, asked = True, False
                last, printed = None, 0
                while True:
                    state, mine = status.get('state'), status.get('started_at')
                    if state != 'running' and not status.get('paused_for_search'):
                        if state == 'stopped' and MEMORY_STOP in (status.get('no_drafts') or ''):
                            raise MemoryStopped(status['no_drafts'])
                        if state != 'done':
                            raise RuntimeError(f'Autopilot ended with state {state or "unknown"}.')
                        print(f'{label}  finished: {finished(status)}', flush=True)
                        if status.get('no_drafts'):
                            print(f'{label}  Drafts unavailable: {status["no_drafts"]}', flush=True)
                        return status
                    line = describe(status, twins)
                    phase_changed = last is None or line.split(':')[0] != last.split(':')[0]
                    if line != last and (phase_changed or time.monotonic() - printed >= PRINT_EVERY):
                        print(f'{label}  {line}', flush=True)
                        last, printed = line, time.monotonic()
                    if stop is None:
                        time.sleep(interval)
                    elif stop.wait(interval):
                        raise KeyboardInterrupt
                    status, twins = read_status(app, slug)
            except Reconnected:
                # A restarted app retains the last finished status, but not its in-flight Autopilot.
                continue
    except KeyboardInterrupt:
        if owned or asked:
            stop_project(app, slug, label or f'{slug}:')
        raise


def stop_project(app, slug, label, tries=3):
    """Ask the app to stop the project's Autopilot, again when the connection was lost under the request."""
    for _ in range(tries):
        try:
            app.request('/api/autopilot', {'slug': slug, 'action': 'stop'})
        except Reconnected:
            continue
        except (OSError, RuntimeError):
            break
        print(f'\n{label} stopping Autopilot; completed work is saved.', file=sys.stderr)
        return
    print(f'\n{label} could not confirm cancellation; stop Autopilot in the app.', file=sys.stderr)


def failed(path, state, slug, error):
    """A project's failure: to the end of the queue for one more try, then skipped for this pass. Returns what
    happened to it, for the line the caller prints."""
    state['remaining'].remove(slug)
    retried = state.setdefault('retried', [])
    if slug in retried:
        retried.remove(slug)
        state.setdefault('skipped', {})[slug] = str(error)
        outcome = 'skipped for this pass'
    else:
        retried.append(slug)
        state['remaining'].append(slug)
        outcome = 'will try again after the others'
    save(path, state)
    return outcome


def out_of_memory(path, state, slug, error):
    """A project the app stopped for memory: to the end of the queue, skipped only after MEMORY_TRIES. Returns what
    happened to it, for the line the caller prints."""
    state['remaining'].remove(slug)
    stops = state.setdefault('memory_stops', {})
    stops[slug] = stops.get(slug, 0) + 1
    if stops[slug] >= MEMORY_TRIES:
        state.setdefault('skipped', {})[slug] = f'{error} (stopped for memory {stops.pop(slug)} times)'
        outcome = 'skipped for this pass'
    else:
        state['remaining'].append(slug)
        outcome = 'will try again when there is room'
    save(path, state)
    return outcome


TOTALS = ('matched', 'twins', 'tried', 'repair_done', 'profiles_done')  # the counts `finished` shows, added up over a pass


def done(path, state, slug, status=None):
    state['remaining'].remove(slug)
    if slug in state.get('retried', ()):
        state['retried'].remove(slug)
    state.get('memory_stops', {}).pop(slug, None)
    totals = state.setdefault('totals', {'projects': 0})
    totals['projects'] = totals.get('projects', 0) + 1
    for key in TOTALS:
        if isinstance((status or {}).get(key), int):
            totals[key] = totals.get(key, 0) + status[key]
    save(path, state)


def summary(state):
    """The pass's totals so far, as one line; None before any project finished."""
    totals = state.get('totals') or {}
    if not totals.get('projects'):
        return None
    projects = totals['projects']
    return f"Totals for {_count(projects)} project{'s' if projects != 1 else ''}: {finished(totals)}."


def run_parallel(home, path, state, count, *, make_app=None, interval=5, room=None):
    """Up to `count` projects at once, each with its own connection (each notices an app restart for itself). A
    project is taken off the saved list only when its Autopilot finishes; one that fails is tried once more after the
    others, then skipped (`failed`); one stopped for memory waits for room (`Room`). Returns the failures,
    [(slug, error)]."""
    room = room or Room(count, lambda: headroom(home))
    make_app = make_app or (lambda: App(home))
    lock, stop, failures = threading.Lock(), threading.Event(), []
    running = []

    def work(slug):
        try:
            status = run_project(make_app(), slug, interval, label=f'{slug}:', stop=stop)
        except KeyboardInterrupt:
            return
        except MemoryStopped as error:
            with lock:
                room.stopped()
                outcome = out_of_memory(path, state, slug, error)
            print(f'{slug}: stopped for memory ({outcome})', file=sys.stderr, flush=True)
            return
        except (OSError, ValueError, KeyError, RuntimeError) as error:
            with lock:
                failures.append((slug, error))
                outcome = failed(path, state, slug, error)
            print(f'{slug}: stopped: {error} ({outcome})', file=sys.stderr, flush=True)
            return
        with lock:
            done(path, state, slug, status)
            left = len(state['remaining'])
            room.finished()
        print(f'{slug}: done; {left} projects remaining', flush=True)

    try:
        while True:
            running = [t for t in running if t.is_alive()]
            with lock:
                busy = {t.name for t in running}
                waiting = [slug for slug in state['remaining'] if slug not in busy]
            while waiting and len(running) < room.limit and room.ready():
                slug = waiting.pop(0)
                with lock:
                    left = len(state['remaining'])
                print(f'{slug}: starting; {left} projects remaining', flush=True)
                thread = threading.Thread(target=work, args=(slug,), name=slug, daemon=True)
                thread.start()
                running.append(thread)
            if running:
                running[0].join(0.5)
            elif waiting:
                time.sleep(0.5)  # for room
            else:
                return failures
    except KeyboardInterrupt:
        stop.set()
        for thread in running:
            thread.join()
        raise


def took(seconds):
    """A duration as people say it: 45 s, 12 min 3 s, 3 h 5 min, 2 d 4 h."""
    seconds = int(round(seconds))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    if days:
        return f'{days} d {hours} h'
    if hours:
        return f'{hours} h {minutes} min'
    if minutes:
        return f'{minutes} min {seconds} s'
    return f'{seconds} s'


def timing(path, state, began, *, out=None):
    """Add this run's time to the pass's (kept in the progress file) and say both."""
    spent = time.monotonic() - began
    state['seconds'] = state.get('seconds', 0) + spent
    state['runs'] = state.get('runs', 0) + 1
    save(path, state)
    line = f'This run took {took(spent)}.'
    if state['runs'] > 1:
        line += f" The pass took {took(state['seconds'])} over {state['runs']} runs."
    print(line, file=out or sys.stdout, flush=True)


def one_at_a_time(path):
    """An exclusive lock on the progress file's batch, held until the process ends; None when another holds it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = open(path.with_name(path.name + '.lock'), 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return None
    return lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', type=Path, help='the app\'s data home (default: DECOMP_HOME, else the running app\'s)')
    parser.add_argument('--project', action='append', metavar='SLUG')
    parser.add_argument('--progress-file', type=Path)
    parser.add_argument('--parallel', type=int, default=1, metavar='N',
                        help='projects to run at once (default 1; they share the app, see above)')
    args = parser.parse_args()
    if args.parallel < 1:
        parser.error('--parallel needs at least 1')
    args.home = args.home or default_home()
    app = App(args.home)
    path = args.progress_file or app.home / '.decomp' / 'autopilot-batch.json'
    lock = one_at_a_time(path)
    if lock is None:
        print(f'Another Autopilot batch is already running with {path}; this one exits.', file=sys.stderr)
        return 0
    state, began = None, time.monotonic()
    try:
        projects = app.read('/api/projects?brief=1')
        state = queue(path, projects, args.project)
        if args.parallel > 1:
            run_parallel(app.home, path, state, args.parallel)
        room = Room(1, lambda: headroom(app.home))
        while state['remaining']:
            if not room.ready():
                time.sleep(0.5)
                continue
            slug = state['remaining'][0]
            print(f'{slug}: {len(state["remaining"])} projects remaining', flush=True)
            try:
                status = run_project(app, slug)
            except MemoryStopped as error:
                room.stopped()
                print(f'{slug}: stopped for memory ({out_of_memory(path, state, slug, error)})', file=sys.stderr, flush=True)
                continue
            except (OSError, ValueError, KeyError, RuntimeError) as error:
                print(f'{slug}: stopped: {error} ({failed(path, state, slug, error)})', file=sys.stderr, flush=True)
                continue
            done(path, state, slug, status)
            room.finished()
        skipped = state.get('skipped') or {}
        print('All projects completed. The next run starts from the first project.')
        if line := summary(state):
            print(line)
        timing(path, state, began)
        if skipped:
            print(f'{len(skipped)} skipped after failing twice, or running out of memory {MEMORY_TRIES} times (kept in {path}):', file=sys.stderr)
            for slug, error in skipped.items():
                print(f'  {slug}: {error}', file=sys.stderr)
        return 0
    except KeyboardInterrupt:
        if state is not None and (line := summary(state)):
            print(f'So far this pass. {line}', file=sys.stderr)
        if state is not None:
            timing(path, state, began, out=sys.stderr)
        return 130
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(f'Autopilot batch stopped: {error}. Progress is saved in {path}.', file=sys.stderr)
        if state is not None and (line := summary(state)):
            print(f'So far this pass. {line}', file=sys.stderr)
        if state is not None:
            timing(path, state, began, out=sys.stderr)
        return 1
    finally:
        lock.close()


if __name__ == '__main__':
    sys.exit(main())
