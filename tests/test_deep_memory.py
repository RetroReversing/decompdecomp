import os
import subprocess
import sys
import time

import pytest

from decompnet.app import deep_memory

pytestmark = pytest.mark.skipif(os.name == "nt", reason="no memory reader on Windows yet")

HOLD = "import sys, time; held = bytearray(b'x') * (300 << 20); print('ready', flush=True); time.sleep(60)"
# a search process with a small parent: the one holding the memory is the one to stop, not the tree's root
PARENT = f"import subprocess, sys; c = subprocess.Popen([sys.executable, '-c', {HOLD!r}]); c.wait(); print(c.returncode, flush=True)"


@pytest.fixture
def parent(monkeypatch):
    monkeypatch.setattr(deep_memory, "_ROOTS", [])
    monkeypatch.setattr(deep_memory.limits, "MEMORY_SNAPSHOT_SECONDS", 0)
    process = subprocess.Popen([sys.executable, "-c", PARENT], stdout=subprocess.PIPE, text=True)
    assert process.stdout.readline().strip() == "ready"
    yield process
    process.kill()
    process.wait()


def test_the_biggest_process_under_a_search_is_stopped(parent, monkeypatch):
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 150 << 20)
    deep_memory.watch(parent)  # (its thread looks by itself)
    assert parent.stdout.readline().strip() == "-9"
    assert parent.wait(timeout=10) == 0


def test_under_the_ceiling_nothing_is_stopped(parent, monkeypatch):
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 4 << 30)
    deep_memory.watch(parent)
    time.sleep(deep_memory.CHECK_SECONDS)
    assert deep_memory.check() is None and parent.poll() is None


def test_the_ceiling_is_half_the_memory_unless_set(monkeypatch):
    monkeypatch.setattr(deep_memory.limits, "_total_memory", lambda: 64 << 30)
    monkeypatch.delenv("DECOMP_DEEP_MAX_RAM_PERCENT", raising=False)
    assert deep_memory.ceiling_bytes() == 32 << 30
    for value, expected in (("25", 16 << 30), ("0", 0), ("off", 0), ("junk", 32 << 30), ("500", 32 << 30)):
        monkeypatch.setenv("DECOMP_DEEP_MAX_RAM_PERCENT", value)
        assert deep_memory.ceiling_bytes() == expected, value


def test_a_lane_is_stopped_before_the_worker_that_coordinates_them():
    children = {1: (2, 3, 4), 2: (5,)}
    # the reported case: the worker was a little bigger than each lane, so the whole search was stopped
    used = {1: 3650, 2: 3400, 3: 3500, 4: 3300, 5: 50}
    assert deep_memory._victim(used, children) == 3
    # a worker that ran away itself is still the one to stop
    assert deep_memory._victim({**used, 1: 22000}, children) == 1


def test_the_whole_app_counts_and_only_a_registered_process_is_stopped(parent, monkeypatch):
    """Ten Autopilot workers took 76 GB beside a ceiling that counted only the Deep Permuter's processes."""
    unregistered = subprocess.Popen([sys.executable, "-c", HOLD], stdout=subprocess.PIPE, text=True)  # an agent's CLI, say
    try:
        assert unregistered.stdout.readline().strip() == "ready"
        assert deep_memory.app_bytes() > 600 << 20
        # each of the two trees is under it, only the app's total is over
        monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 500 << 20)
        monkeypatch.setattr(deep_memory, "_relieve", lambda total, ceiling: None)
        assert deep_memory.check() is None and unregistered.poll() is None  # nothing registered: nothing stopped
        deep_memory._ROOTS.append(parent)
        killed = deep_memory.check()
        assert killed not in (None, unregistered.pid) and "of memory, over its limit of" in deep_memory.stopped(killed)  # tools/autopilot_all.py reads it
        assert parent.stdout.readline().strip() == "-9" and unregistered.poll() is None
    finally:
        unregistered.kill()
        unregistered.wait()


def test_the_app_empties_its_caches_before_anything_is_stopped(monkeypatch):
    from decompnet.read_cache import ReadCache
    cache = ReadCache()
    cache.get("rows", 1, lambda: "x" * 100_000)
    monkeypatch.setattr(deep_memory, "_ROOTS", [])
    monkeypatch.setattr(deep_memory, "_RELIEVED", [float("-inf")])
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: deep_memory.app_bytes() * 10 // 9)  # 90% used
    assert deep_memory.check() is None and not cache.entries


def test_a_nearly_full_computer_halves_the_ceiling(monkeypatch):
    memory = 100 << 30
    monkeypatch.setattr(deep_memory.limits, "_total_memory", lambda: memory)
    monkeypatch.setattr(deep_memory, "_available", lambda: 3 << 30)
    assert deep_memory._starved(30 << 30) and not deep_memory._starved(20 << 30)  # (others fill it: not the app's to fix)
    monkeypatch.setattr(deep_memory, "_available", lambda: 30 << 30)
    assert not deep_memory._starved(30 << 30)


def test_another_worker_starts_only_with_room_for_it(monkeypatch):
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 8 << 30)
    monkeypatch.setattr(deep_memory, "app_bytes", lambda: 1 << 30)
    monkeypatch.setattr(deep_memory, "_available", lambda: 5 << 30)
    assert deep_memory.fits(2 << 30, others=2)
    assert not deep_memory.fits(2 << 30, others=3)  # those running may still grow
    monkeypatch.setattr(deep_memory, "app_bytes", lambda: 5 << 30)
    assert not deep_memory.fits(2 << 30)
    monkeypatch.setattr(deep_memory, "app_bytes", lambda: 1 << 30)
    monkeypatch.setattr(deep_memory, "_available", lambda: 1 << 30)
    assert not deep_memory.fits(2 << 30)


def test_headroom_is_what_the_named_app_has_left(parent, monkeypatch):
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 1 << 30)
    left = deep_memory.headroom(parent.pid)
    assert 0 < left < 724 << 20  # (its child holds 300 MB)
    assert deep_memory.headroom(1 << 30) is None  # no such process
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 0)
    assert deep_memory.headroom(parent.pid) is None


def test_a_long_lived_helper_is_outgrown_past_its_share_and_not_while_young(monkeypatch):
    from decompnet import limits
    monkeypatch.delenv("DECOMP_HELPER_MAX_MB", raising=False)
    for total, limit in ((8 << 30, 512 << 20), (24 << 30, 1 << 30), (256 << 30, 3 << 30)):
        monkeypatch.setattr(limits, "_total_memory", lambda total=total: total)
        assert deep_memory.helper_limit_bytes() == limit
    monkeypatch.setenv("DECOMP_HELPER_MAX_MB", "600")
    sizes = {7: 601 << 20, 8: 599 << 20}
    monkeypatch.setattr(deep_memory, "footprint", sizes.get)
    now = deep_memory.time.monotonic()
    old = now - deep_memory.HELPER_MIN_SECONDS - 1
    assert deep_memory.outgrown(7, old) == 601 << 20
    assert deep_memory.outgrown(8, old) == 0
    assert deep_memory.outgrown(7, now) == 0
    monkeypatch.setenv("DECOMP_HELPER_MAX_MB", "0")
    assert deep_memory.outgrown(7, old) == 0


def test_footprint_reads_a_live_process_and_none_for_an_ended_one():
    if os.name == "nt":
        pytest.skip("no reader there")
    assert deep_memory.footprint(os.getpid()) > 1 << 20
    assert deep_memory.footprint(2 ** 22 + 12345) == 0


def test_the_process_workers_are_forked_from_is_counted_but_never_stopped(parent, monkeypatch):
    """It was often the biggest one left, so it was stopped, and every worker then started an interpreter of its own."""
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 150 << 20)
    monkeypatch.setattr(deep_memory, "_relieve", lambda total, ceiling: None)
    monkeypatch.setattr(deep_memory, "_start_locked", lambda: None)
    monkeypatch.setattr(deep_memory, "_SPARED", set())
    big = subprocess.Popen([sys.executable, "-c", HOLD.replace("300", "400")], stdout=subprocess.PIPE, text=True)
    try:
        assert big.stdout.readline().strip() == "ready"
        deep_memory.watch(big, spare=True)
        assert deep_memory.check() is None and big.poll() is None  # nothing else to stop
        deep_memory.watch(parent)
        assert deep_memory.check() not in (None, big.pid)  # smaller, but it can be
        assert parent.stdout.readline().strip() == "-9" and big.poll() is None
    finally:
        big.kill()
        big.wait()


def test_new_work_waits_near_the_ceiling_and_goes_on_after_a_while(monkeypatch):
    monkeypatch.setattr(deep_memory, "ceiling_bytes", lambda: 8 << 30)
    used = [7 << 30]
    monkeypatch.setattr(deep_memory, "_owner_bytes", lambda: used[0])
    assert deep_memory.tight() and not deep_memory.tight(deep_memory.PAUSE_SHARE)
    assert deep_memory.wait_for_room() < 0.1  # tight, but not close to it
    used[0] = 15 << 29
    looks = []

    def check():
        looks.append(1)
        if len(looks) == 2:
            used[0] = 5 << 30
    assert 0.4 < deep_memory.wait_for_room(check) < 5 and len(looks) == 2  # until there is room
    used[0] = 15 << 29
    monkeypatch.setattr(deep_memory, "PAUSE_SECONDS", 0.5)
    assert 0.4 < deep_memory.wait_for_room() < 5  # and never for good

    def cancelled():
        raise RuntimeError("stopped")
    with pytest.raises(RuntimeError):
        deep_memory.wait_for_room(cancelled)


def test_a_helper_process_measures_the_app_it_belongs_to(parent, monkeypatch):
    monkeypatch.setattr(deep_memory, "_USED", [float("-inf"), 0])
    monkeypatch.setenv(deep_memory.OWNER_ENV, str(parent.pid))
    assert 300 << 20 < deep_memory._owner_bytes() < 500 << 20
    monkeypatch.setattr(deep_memory, "_USED", [float("-inf"), 0])
    monkeypatch.setenv(deep_memory.OWNER_ENV, str(1 << 30))  # it has quit: this process's own
    assert deep_memory._owner_bytes() > 0


def test_a_helper_is_replaced_sooner_while_memory_is_tight(monkeypatch):
    monkeypatch.setenv("DECOMP_HELPER_MAX_MB", "1000")
    monkeypatch.setattr(deep_memory, "footprint", lambda pid: 600 << 20)
    old = time.monotonic() - deep_memory.HELPER_MIN_SECONDS - 1
    monkeypatch.setattr(deep_memory, "tight", lambda: False)
    assert deep_memory.outgrown(7, old) == 0
    monkeypatch.setattr(deep_memory, "tight", lambda: True)
    assert deep_memory.outgrown(7, old) == 600 << 20
    monkeypatch.setattr(deep_memory, "footprint", lambda pid: 300 << 20)
    assert deep_memory.outgrown(7, old) == 0  # about what a new one starts at


def test_tight_memory_closes_idle_projects_and_drops_their_games(tmp_path):
    from types import SimpleNamespace

    from decompnet.app.engine import RomNetwork
    from tests.test_lazy_project_stores import upgraded
    from tests.test_project_database_migration import close
    net = RomNetwork(upgraded(tmp_path), tmp_path / "home", project_databases=True)
    try:
        assert net in deep_memory._RELIEVERS
        net.project_activity = SimpleNamespace(active=lambda slug: slug == "second")
        for cache in (net._syms, net._roms, net._xrefs, net._ops, net._asm_names, net._cmaps):
            cache.update({1: "first", 2: "second"})
        asked = []
        net._project_files.trim_idle = asked.append
        net.release_memory()
        assert all(list(cache) == [2] for cache in (net._syms, net._roms, net._xrefs, net._ops, net._asm_names, net._cmaps))
        assert asked and asked[0] < 24
    finally:
        close(net)


def test_idle_proposal_workers_close_sooner_while_memory_is_tight(monkeypatch):
    from types import SimpleNamespace

    from decompnet.app import deep_proposals
    closed = []
    pool = deep_proposals.Pool(1)
    try:
        worker = SimpleNamespace(idle_since=100, close=lambda: closed.append(1), closed=SimpleNamespace(is_set=lambda: False))
        pool.idle, pool.idle_seconds = [worker], 60
        monkeypatch.setattr(deep_memory, "tight", lambda: False)
        assert pool.reap_idle(now=110) == 1 and not closed
        monkeypatch.setattr(deep_memory, "tight", lambda: True)
        assert pool.reap_idle(now=110) == 0 and closed
    finally:
        pool.close()
