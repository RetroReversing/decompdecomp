"""Bounded, single-flight caches for derived read-only results; callers supply input revisions."""
import logging
import sqlite3
import sys
import threading
import time
import weakref
from collections import OrderedDict
from contextlib import contextmanager
from itertools import islice

from . import db_diagnostics

READ_WAIT_SECONDS = 10
DEFAULT_MAX_ENTRIES = 128
DEFAULT_MAX_BYTES = 96 * 1024 * 1024  # soft budget per ReadCache (one project's): a big game's fingerprints are 45 MB
# What every ReadCache of the process may hold together. Each project has a cache of its own, and work that reads all of a
# home's 300 games filled one after another: ten Autopilot workers held 3-5 GB each.
TOTAL_MAX_BYTES = 512 * 1024 * 1024
_ESTIMATE_SAMPLES = (16, 16, 8, 4)  # items looked at in a container, by how deep it is


def _estimate_bytes(value, *, _depth: int = 0) -> int:
    """Fast size estimate for cache accounting: a few items of each container, a few levels down, never a whole graph.

    An object counts with its attributes. By its own size alone a function's fingerprint (twins.Print) was 48 bytes
    instead of 2,300, so 281 MB of them counted as 14 and no budget here ever filled."""
    if value is None or isinstance(value, (bool, int, float)):
        return 32
    if isinstance(value, (bytes, bytearray, memoryview)):
        return len(value) + 33
    size = sys.getsizeof(value)
    if isinstance(value, (str, type)) or _depth >= len(_ESTIMATE_SAMPLES):
        return size
    if isinstance(value, dict):
        items = value.items()
    elif isinstance(value, (list, tuple, set, frozenset, sqlite3.Row)):
        items = value
    else:
        held = getattr(value, '__dict__', None)
        return size if not held else size + sum(_estimate_bytes(v, _depth=_depth + 1) for v in list(held.values())[:32])
    count = len(value)
    sample = [_estimate_bytes(item[0], _depth=_depth + 1) + _estimate_bytes(item[1], _depth=_depth + 1)
              if isinstance(value, dict) else _estimate_bytes(item, _depth=_depth + 1)
              for item in islice(items, _ESTIMATE_SAMPLES[_depth])]
    return size + (sum(sample) * count // len(sample) if sample else 0)


def drop_oldest(cache: dict, limit: int) -> None:
    """The oldest entries of a dict that several threads fill without a lock go, until `limit` are left.

    `del cache[next(iter(cache))]` failed an agent's call when another thread added or dropped an entry between its
    steps: a crash report's "dictionary changed size during iteration", or a KeyError for an entry both picked."""
    while len(cache) > limit:
        try:
            cache.pop(next(iter(cache)), None)
        except (RuntimeError, StopIteration):  # (changed or emptied under it: look again)
            continue


class ReadPending(TimeoutError):
    """Another reader owns this metadata build; retry without treating it as a broken tool."""


PATIENT_ATTEMPTS = 6  # each waits READ_WAIT_SECONDS in get(): about a minute in all
PATIENT_PAUSE = 1.0
JOB_ATTEMPTS = 60  # a job the user can stop: about ten minutes, as a big game's fingerprints take longer than one
_patience = threading.local()


@contextmanager
def patient(*, attempts: int | None = None, check_cancel=None):
    """Every cache read this thread makes in the block waits as `patiently` does, whichever call makes it.

    For a thread that is a background worker or a job from start to end (a helper's session, support.Jobs): each read
    of shared metadata in them is a place a busy app could end the work, and wrapping them one by one left the next
    one to an error report (a helper's thread ended in its session's last bookkeeping). `attempts` is how often a
    `patiently` in the block asks when it doesn't say itself; other reads ask PATIENT_ATTEMPTS times."""
    before = getattr(_patience, 'scope', None)
    _patience.scope = (attempts, check_cancel)
    try:
        yield
    finally:
        _patience.scope = before


def patience():
    """This thread's patience, for `resumed` in a thread that works for it."""
    return getattr(_patience, 'scope', None)


@contextmanager
def resumed(scope):
    """The patience of the thread that handed this work over (`patience()` there), or none.

    A job's own thread waited for shared metadata, but the threads it fans its trials out to did not: the
    identical-code search of every game ended on the first trial whose game was still being read."""
    before = patience()
    _patience.scope = scope
    try:
        yield
    finally:
        _patience.scope = before


def patiently(read, *, attempts: int | None = None, check_cancel=None, what: str = 'shared metadata'):
    """`read()`, asked again while another thread is still building a cache entry it needs (ReadPending).

    For background work and user-started jobs only, never a request thread (those answer 503, server.fail): the
    bounded wait in get() keeps a page from hanging, but a job that hit it once failed outright (a deep pass ended in
    its twin check, a finished deep search was filed as an error, the automatic compiler checks were logged as a
    crash) although nothing was wrong but timing. `check_cancel` lets a Stop end the wait. The last ReadPending is
    raised, for the caller to keep its work pending and retry later."""
    scope = getattr(_patience, 'scope', None)
    if scope is not None:
        attempts = scope[0] if attempts is None else attempts
        check_cancel = check_cancel or scope[1]
    attempts = max(1, PATIENT_ATTEMPTS if attempts is None else attempts)
    for attempt in range(attempts):
        _patience.scope = None  # (this loop does the waiting: a read inside it asks once)
        try:
            return read()
        except ReadPending:
            if attempt + 1 >= attempts:
                raise
            logging.getLogger('decompdecomp').info('Waiting for %s that another task is still preparing', what)
            if check_cancel is not None:
                check_cancel()
            time.sleep(PATIENT_PAUSE)
            if check_cancel is not None:
                check_cancel()
        finally:
            _patience.scope = scope


_CACHES: weakref.WeakSet = weakref.WeakSet()  # every ReadCache of the process
_CACHES_LOCK = threading.Lock()


def trim_all(keep_bytes: int, *, but=None) -> int:
    """Empty the least recently used caches of the process until all of them hold at most `keep_bytes` together (`but`
    is left alone: the one just used). Returns the bytes dropped. Call it with no cache's lock held."""
    with _CACHES_LOCK:
        caches = list(_CACHES)
    total = sum(cache.total_bytes for cache in caches)
    dropped = 0
    for cache in sorted(caches, key=lambda cache: cache.used):
        if total - dropped <= keep_bytes:
            break
        if cache is but or not cache.total_bytes or not cache.lock.acquire(blocking=False):
            continue  # (a cache in use right now is not the one to empty)
        try:
            before = cache.total_bytes
            cache.clear_idle()
            dropped += before - cache.total_bytes
        finally:
            cache.lock.release()
    return dropped


class ReadCache:
    def __init__(self, bypass=lambda: False, *, max_entries: int = DEFAULT_MAX_ENTRIES,
                 max_bytes: int = DEFAULT_MAX_BYTES):
        self.bypass = bypass
        self.max_entries = max(1, int(max_entries))
        self.max_bytes = max(1, int(max_bytes))
        self.lock = threading.RLock()
        self.entries = OrderedDict()
        self.total_bytes = 0
        self.used = time.monotonic()  # when it was last read (trim_all)
        with _CACHES_LOCK:
            _CACHES.add(self)

    def _evict(self, key):
        entry = self.entries.pop(key, None)
        if entry is not None:
            self.total_bytes = max(0, self.total_bytes - entry.get('bytes', 0))

    def _trim(self):
        # First drop expired non-in-flight TTL entries so stale large results don't linger.
        now = time.monotonic()
        expired = [k for k, entry in self.entries.items()
                   if not entry['users'] and entry.get('has_ttl') and now >= entry.get('expires', 0)]
        for key in expired:
            self._evict(key)
        # Never evict an in-flight entry: another reader must join its existing build.
        while len(self.entries) > self.max_entries:
            for oldest, entry in self.entries.items():
                if not entry['users']:
                    break
            else:
                return
            self._evict(oldest)
        # Enforce soft byte budget while always allowing at least one completed hot entry.
        while self.total_bytes > self.max_bytes and len(self.entries) > 1:
            for oldest, entry in self.entries.items():
                if not entry['users']:
                    break
            else:
                return
            self._evict(oldest)

    def clear_idle(self) -> int:
        """Drop all cached entries that have no in-flight readers/builders."""
        with self.lock:
            idle = [k for k, entry in self.entries.items() if not entry['users']]
            for key in idle:
                self._evict(key)
            return len(idle)

    def stats(self) -> dict:
        with self.lock:
            in_flight = sum(1 for entry in self.entries.values() if entry['users'])
            return {'entries': len(self.entries), 'bytes': self.total_bytes, 'in_flight': in_flight}

    def peek(self, key, version):
        """(True, value) when a finished entry is there for exactly this version (and fresh), else (False, None). It
        never builds or stores: a reader inside a write transaction may reuse what the committed rows built, but what
        it builds itself can include its own uncommitted writes and must not reach anyone else. So it ignores
        `bypass` (a store's is "inside a transaction"): the caller compares versions read inside its transaction."""
        with self.lock:
            entry = self.entries.get(key)
            if (entry is None or 'value' not in entry or entry['version'] != version
                    or (entry.get('has_ttl') and time.monotonic() >= entry.get('expires', 0))):
                return False, None
            self.entries.move_to_end(key)
            return True, entry['value']

    def get(self, key, version, build, ttl=None):
        if self.bypass():
            return build()
        if getattr(_patience, 'scope', None) is not None:
            return patiently(lambda: self._get(key, version, build, ttl), attempts=PATIENT_ATTEMPTS)
        return self._get(key, version, build, ttl)

    def _get(self, key, version, build, ttl):
        self.used = time.monotonic()
        built = False
        with self.lock:
            entry = self.entries.setdefault(key, {'lock': threading.RLock(), 'users': 0, 'bytes': 0, 'has_ttl': False})
            if ('value' in entry and entry['version'] == version and
                    (ttl is None or time.monotonic() < entry['expires'])):
                self.entries.move_to_end(key)
                return entry['value']
            entry['users'] += 1
            self.entries.move_to_end(key)
            self._trim()
        try:
            if not entry['lock'].acquire(timeout=READ_WAIT_SECONDS):
                db_diagnostics.read_pending(key)
                raise ReadPending('Shared metadata is still being prepared. Try again shortly.')
            try:
                if entry.get('builder') == threading.get_ident():
                    raise RuntimeError('A read cache cannot recursively build its own entry.')
                if ('value' not in entry or entry['version'] != version or
                        (ttl is not None and time.monotonic() >= entry['expires'])):
                    entry['builder'] = threading.get_ident()
                    try:
                        value = build()  # failures never replace the last successful result
                        built = True
                        size = _estimate_bytes(value)
                        with self.lock:
                            old_size = entry.get('bytes', 0)
                            entry.update(version=version, value=value, bytes=size,
                                         has_ttl=ttl is not None, expires=time.monotonic() + (ttl or 0))
                            if self.entries.get(key) is entry:
                                self.total_bytes = max(0, self.total_bytes - old_size + size)
                    finally:
                        entry.pop('builder', None)
                return entry['value']
            finally:
                entry['lock'].release()
        finally:
            with self.lock:
                entry['users'] -= 1
                self._trim()
            if built:
                trim_all(TOTAL_MAX_BYTES, but=self)
