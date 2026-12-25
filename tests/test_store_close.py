"""A Store gives back the -shm descriptor it reads the WAL's stamp through (Store.close), and the fork engine's
score cache is one project's to forget without disturbing another's attempts (ForkEngine._forget_scores)."""
from __future__ import annotations

import gc
import os
import threading
from collections import OrderedDict
from types import SimpleNamespace

import pytest

from decompnet.app.forkengine import ForkEngine
from decompnet.store import Store

needs_pread = pytest.mark.skipif(not hasattr(os, "pread"), reason="the -shm stamp is read with pread")


def _open(fd: int) -> bool:
    try:
        os.fstat(fd)
    except OSError:
        return False
    return True


def _stamped(path) -> tuple[Store, int]:
    store = Store(path)
    with store.tx() as db:
        db.execute("INSERT OR REPLACE INTO settings VALUES('k','v')")
    assert store._wal_stamp() is not None, "a WAL database has a stamp to read"
    return store, store._shm_fd


@needs_pread
def test_close_gives_back_the_shm_descriptor_and_opens_none_again(tmp_path):
    store, fd = _stamped(tmp_path / "a.db")
    assert fd is not None and _open(fd)
    store.close()
    assert not _open(fd) and store._shm_fd is None
    assert store._wal_stamp() is None and store._shm_fd is None, "a closed store opens nothing again"
    store.close()  # (twice is once)


@needs_pread
def test_opening_and_closing_many_stores_keeps_no_descriptors(tmp_path):
    held = []
    for i in range(40):
        store, fd = _stamped(tmp_path / f"{i}.db")
        held.append(fd)
        store.close()
    assert not any(_open(fd) for fd in set(held))


@needs_pread
def test_a_store_dropped_with_only_its_connection_closed_still_gives_it_back(tmp_path):
    store, fd = _stamped(tmp_path / "a.db")
    store.close_readers()
    store.conn.close()
    del store
    gc.collect()
    assert not _open(fd)


@needs_pread
def test_a_failed_read_closes_the_descriptor_once(tmp_path, monkeypatch):
    store, fd = _stamped(tmp_path / "a.db")
    closed = []
    real = os.close
    monkeypatch.setattr(os, "close", lambda n: (closed.append(n), real(n))[1])
    monkeypatch.setattr(os, "pread", lambda *args: (_ for _ in ()).throw(OSError("gone")))
    assert store._wal_stamp() is None
    store._close_shm(fd)  # the second thread whose read failed: the number may be another file's by now
    assert closed.count(fd) == 1
    monkeypatch.undo()
    store.close()


def _engine():
    engine = object.__new__(ForkEngine)  # the cache alone: no project, no tools
    engine._scores = OrderedDict()
    engine._scores_lock = threading.Lock()
    return engine


def test_forgetting_a_projects_scores_leaves_the_others():
    engine = _engine()
    for pid in (1, 2):
        for name in ("a", "b"):
            engine._keep_scores({"id": pid}, SimpleNamespace(name=name, base=None), "text", {"f": 100.0})
    cache = engine._scores
    engine._forget_scores(1)
    assert engine._scores is cache, "in place: a score another project adds meanwhile isn't lost with a swapped dict"
    assert list(cache) == [(2, "a"), (2, "b")]
    assert engine._last_scores({"id": 2}, SimpleNamespace(name="a")) == {"f": 100.0}


def test_another_projects_attempts_do_not_break_forgetting():
    engine, errors, stop = _engine(), [], threading.Event()

    def attempts():
        n = 0
        while not stop.is_set():
            n += 1
            engine._keep_scores({"id": 2}, SimpleNamespace(name=f"u{n % 300}", base=None), "text", {"f": 1.0})

    worker = threading.Thread(target=attempts)
    worker.start()
    try:
        for _ in range(300):
            for name in range(20):
                engine._keep_scores({"id": 1}, SimpleNamespace(name=f"v{name}", base=None), "text", {})
            try:
                engine._forget_scores(1)
            except RuntimeError as error:  # "OrderedDict mutated during iteration"
                errors.append(error)
    finally:
        stop.set()
        worker.join()
    assert not errors
    assert not any(key[0] == 1 for key in engine._scores) and any(key[0] == 2 for key in engine._scores)
