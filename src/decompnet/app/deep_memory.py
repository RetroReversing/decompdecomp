"""One memory ceiling for the app and everything it started: half the computer's RAM, all the processes together.

Three repair families built every candidate before keeping 40, and one search process reached 22 GB, with the
computer swapping and nothing to stop it: the per-compiler limits don't cover the search processes, and the Rust
lane's own recycle (rust_permuter.lanes_max_rss_bytes) only stops giving an over-cap process new work. Every search
process is registered here as it starts (`watch`). While the processes under them use more than the ceiling
together, the biggest one is killed, but not one that mostly coordinates others (`_victim`); the search records that
function as an error and its own recovery starts a fresh process. DECOMP_DEEP_MAX_RAM_PERCENT changes the share, `0`
or `off` turns it off.

It began as the Deep Permuter's own. Ten Autopilot workers of 3-5 GB, which nothing counted, then took a 128 GB Mac to
76 GB and macOS's "Your system has run out of application memory". So Autopilot's workers are registered too, and the
total is that of the whole app: its own process and all it started, agents included. Only registered processes are ever
stopped (their work is saved as it goes and starts again); when the rest is what's big, the app empties its caches and
says so in its log. The same happens below the ceiling when the whole computer is nearly out of memory (`_starved`), and
`fits` lets another Autopilot start only while there is room for it.

Stopping comes last. It stopped 1,400 processes in one night on a 16 GB Mac, nine in ten of them proposal workers of
under 300 MB that were asked for again at once, so their work was done over and the total stayed where it was. From
RELIEF_SHARE on the app closes idle projects and empties its caches, and helpers are replaced at half their usual size
(`outgrown`); from PAUSE_SHARE on a search waits before it starts another proposal worker (`wait_for_room`). A process
others are forked from (`spare`) is never the one stopped.

Memory is what the system charges the process: on macOS its footprint, which counts compressed and swapped pages
(resident size alone shrinks just when a runaway process starts to swap), on Linux resident plus swap. Windows has
no reader here yet, so no ceiling (ROADMAP.md).
"""

from __future__ import annotations

import logging
import os
import signal
import struct
import sys
import threading
import time
import weakref
from pathlib import Path

from .. import limits

log = logging.getLogger("decompdecomp")
DEFAULT_PERCENT = 50
CHECK_SECONDS = 0.5
IDLE_CHECK_SECONDS = 5  # with no registered process running: only the app itself can grow
RELIEF_SHARE = 0.8  # of the ceiling: past it the app empties its caches, before anything has to be stopped
RELIEF_SECONDS = 60
PAUSE_SHARE = 0.9  # past it, starting another proposal worker waits (wait_for_room)
PAUSE_SECONDS = 20  # at most: a search goes on slowly rather than not at all
OWNER_ENV = "DECOMP_MEMORY_OWNER"  # the app's pid, for the processes it starts: they share its ceiling
START_SHARE = 0.75  # of the ceiling: new Autopilots start only below it, so those running have room to grow
STARVED_PERCENT = 4  # of the computer's memory still available: less, and the ceiling is a quarter of it instead of half
HELPER_CHECK_SECONDS = 30  # how often a long-lived helper's size is looked at
HELPER_TIGHT_BYTES = 384 << 20  # the least a helper is replaced at while memory is tight: they start at about 240 MB
HELPER_MIN_SECONDS = 600  # and how long each one runs at least (outgrown)
AVAILABLE_SECONDS = 5  # how long one reading of the available memory is used (on macOS it starts a process)

_LOCK = threading.Lock()
_ROOTS: list = []  # the Popen-like handles (`pid`, `poll()`) of the search processes running
_THREAD: threading.Thread | None = None
_SPARED: set[int] = set()  # pids never stopped, though what they started may be
_RELIEVERS: weakref.WeakSet = weakref.WeakSet()  # engines whose release_memory() _relieve calls
_USED = [float("-inf"), 0]  # when the app's total was last read, and what it was
_STOPPED: dict[int, str] = {}  # pid -> why the ceiling stopped it, for whoever started it to show
_RELIEVED = [float("-inf")]
_AVAILABLE = [float("-inf"), None]


def ceiling_bytes() -> int:
    """The most memory the Deep Permuter's processes may use together, or 0 for no ceiling."""
    raw = os.environ.get("DECOMP_DEEP_MAX_RAM_PERCENT", "").strip().lower()
    if raw == "off":
        return 0
    try:
        percent = float(raw) if raw else DEFAULT_PERCENT
    except ValueError:
        percent = DEFAULT_PERCENT
    if not 0 < percent <= 100:
        return 0 if percent == 0 else limits._total_memory() * DEFAULT_PERCENT // 100
    return int(limits._total_memory() * percent / 100)


def _start_locked() -> None:
    global _THREAD
    if os.name != "nt" and (_THREAD is None or not _THREAD.is_alive()):
        _THREAD = threading.Thread(target=_run, daemon=True, name="memory-ceiling")
        _THREAD.start()


def start() -> None:
    """Watch the app itself from its start, whether or not it ever starts a registered process."""
    os.environ[OWNER_ENV] = str(os.getpid())
    with _LOCK:
        _start_locked()


def watch(process, *, spare=False):
    """Count `process` and everything it starts against the ceiling until it ends. Returns it. `spare`: never stop it
    itself. The process proposal workers are forked from holds what they share: stopping it freed almost nothing, and
    every worker until the next one was ready started an interpreter of its own, three times the memory."""
    with _LOCK:
        (_SPARED.add if spare else _SPARED.discard)(getattr(process, "pid", None))
        _ROOTS[:] = [root for root in _ROOTS if root.poll() is None]
        _ROOTS.append(process)
        _STOPPED.pop(getattr(process, "pid", None), None)  # (a pid used again)
        _start_locked()
    return process


def relieves(engine) -> None:
    """Have `engine.release_memory()` called whenever memory gets tight, for as long as the engine lives."""
    _RELIEVERS.add(engine)


def stopped(pid: int) -> str | None:
    """Why the ceiling stopped this process, or None when it didn't."""
    return _STOPPED.get(pid)


def _memory_of(pid: int, resident: int) -> int:
    if sys.platform == "darwin":
        lib = limits._libproc()
        if lib is not None:
            import ctypes
            usage = ctypes.create_string_buffer(96)  # <sys/resource.h>: rusage_info_v0, ri_phys_footprint at 72
            if lib.proc_pid_rusage(pid, 0, usage) == 0:
                return struct.unpack_from("=Q", usage, 72)[0]
    elif sys.platform.startswith("linux"):
        try:
            for line in Path(f"/proc/{pid}/status").read_text(encoding="ascii", errors="replace").splitlines():
                if line.startswith("VmSwap:"):
                    return resident + int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            pass
    return resident


def _victim(used: dict[int, int], children) -> int:
    """The biggest process that uses at least as much as everything it started. A cross-game search's worker was a
    little bigger than each of its 18 lanes: killing it ended the whole search and orphaned the lanes, which held
    nearly all the memory. A process with nothing under it always qualifies, and so does a parent that ran away."""
    def below(pid):
        seen, pending = {pid}, list(children.get(pid, ()))
        while pending:
            child = pending.pop()
            if child not in seen:
                seen.add(child)
                pending.extend(children.get(child, ()))
        return sum(used.get(child, 0) for child in seen if child != pid)
    return max((pid for pid in used if used[pid] >= below(pid)), key=used.get, default=max(used, key=used.get))


def _tree(roots, children) -> set[int]:
    seen: set[int] = set()
    pending = list(roots)
    while pending:
        pid = pending.pop()
        if pid not in seen:
            seen.add(pid)
            pending.extend(children.get(pid, ()))
    return seen


def app_bytes() -> int:
    """What this process and everything it started use together."""
    children, resident = limits._process_memory_snapshot()
    return sum(_memory_of(pid, resident[pid]) for pid in _tree([os.getpid()], children) if pid in resident)


def footprint(pid: int) -> int:
    """What one process uses itself, 0 when it can't be told (it ended, or Windows)."""
    if os.name == "nt":
        return 0
    resident = limits._process_memory_snapshot()[1].get(pid)
    return 0 if resident is None else _memory_of(pid, resident)


def helper_limit_bytes() -> int:
    """How big one of the app's long-lived helpers (a tool worker, the tool reader) may grow before a fresh one takes
    its place, or 0 for never. DECOMP_HELPER_MAX_MB, else a 24th of the computer's memory, from 512 MB (they start at
    about 240) to 3 GB: their caches are bounded by projects, not bytes, and after a day on a 16 GB Mac two of them
    held 2.3 of the 8 GB everything may use, most of it swapped out."""
    raw = os.environ.get("DECOMP_HELPER_MAX_MB", "").strip()
    if raw:
        try:
            return max(0, int(raw)) << 20
        except ValueError:
            pass
    return max(512 << 20, min(3 << 30, limits._total_memory() // 24))


def outgrown(pid: int, began: float) -> int:
    """The size of a helper (started at monotonic time `began`) that should be replaced, else 0. Never a young one:
    if a home's ordinary work needs more than the limit, replacing it each time would only keep its caches cold. While
    memory is tight the limit is half: a fresh helper costs a few seconds, a stopped search its work."""
    limit = helper_limit_bytes()
    if limit and tight():
        limit = max(HELPER_TIGHT_BYTES, limit // 2)
    if not limit or time.monotonic() - began < HELPER_MIN_SECONDS:
        return 0
    size = footprint(pid)
    return size if size > limit else 0


def headroom(pid: int) -> int | None:
    """How far the app running as `pid`, with everything it started, is below the ceiling: for a script beside it
    (tools/autopilot_all.py). Negative when over; None when it can't be told or there is no ceiling."""
    ceiling = ceiling_bytes()
    if not ceiling or os.name == "nt":
        return None
    children, resident = limits._process_memory_snapshot()
    if pid not in resident:
        return None
    return ceiling - sum(_memory_of(p, resident[p]) for p in _tree([pid], children) if p in resident)


def _owner_bytes() -> int:
    """What the app this process belongs to uses with all it started, read at most once a second."""
    now = time.monotonic()
    if now - _USED[0] >= 1:
        try:
            owner = int(os.environ.get(OWNER_ENV, ""))
        except ValueError:
            owner = os.getpid()
        children, resident = limits._process_memory_snapshot()
        if owner not in resident:
            owner = os.getpid()
        _USED[:] = [now, sum(_memory_of(pid, resident[pid]) for pid in _tree([owner], children) if pid in resident)]
    return _USED[1]


def tight(share: float = RELIEF_SHARE) -> bool:
    """Whether the app, with everything it started, uses more than `share` of the ceiling."""
    ceiling = 0 if os.name == "nt" else ceiling_bytes()
    return bool(ceiling) and _owner_bytes() > ceiling * share


def wait_for_room(check=lambda: None) -> float:
    """Before starting a process that can wait: hold while the ceiling is close, up to PAUSE_SECONDS. `check` raises
    when the work is cancelled. Returns how long it waited."""
    began = time.monotonic()
    while tight(PAUSE_SHARE) and time.monotonic() - began < PAUSE_SECONDS:
        check()
        time.sleep(0.25)
    return time.monotonic() - began


def _available() -> int | None:
    from . import lane_memory
    now = time.monotonic()
    if now - _AVAILABLE[0] >= AVAILABLE_SECONDS:
        _AVAILABLE[:] = [now, lane_memory.available_bytes()]
    return _AVAILABLE[1]


def _starved(total: int) -> bool:
    """The computer is nearly out of memory and the app holds a good part of it, whatever else is running."""
    memory = limits._total_memory()
    if total <= memory // 4:
        return False
    available = _available()
    return available is not None and available < memory * STARVED_PERCENT // 100


def fits(extra: int, others: int = 0) -> bool:
    """Whether one more process of about `extra` bytes has room beside `others` like it, which may still be growing."""
    ceiling = ceiling_bytes()
    if not ceiling or os.name == "nt":
        return True
    limit = ceiling * START_SHARE
    if (others + 1) * extra > limit or app_bytes() + extra > limit:
        return False
    available = _available()
    return available is None or available >= extra


def _relieve(total: int, ceiling: int) -> None:
    """Drop what the app can read again, at most once every RELIEF_SECONDS."""
    now = time.monotonic()
    if now - _RELIEVED[0] < RELIEF_SECONDS:
        return
    _RELIEVED[0] = now
    from .. import memory_release, read_cache
    before = _memory_of(os.getpid(), limits._process_memory_snapshot()[1].get(os.getpid(), 0))
    for engine in list(_RELIEVERS):
        try:
            engine.release_memory()
        except Exception:  # noqa: BLE001 - what else can be released still is
            log.exception("An engine could not release memory")
    read_cache.trim_all(0)
    memory_release.release(force=True)
    own = _memory_of(os.getpid(), limits._process_memory_snapshot()[1].get(os.getpid(), 0))
    log.warning("decompdecomp and what it started use %d MB (the app itself %d MB), near or over the ceiling of %d MB: "
                "closed idle projects and emptied caches, %d MB less.", total >> 20, own >> 20, ceiling >> 20,
                max(0, before - own) >> 20)


def check() -> int | None:
    """One look: over the ceiling together, kill the biggest registered process (`_victim`). Returns its pid."""
    ceiling = ceiling_bytes()
    if not ceiling:
        return None
    with _LOCK:
        roots = [root.pid for root in _ROOTS if root.poll() is None]
    children, resident = limits._process_memory_snapshot()
    ours = _tree([os.getpid(), *roots], children)
    memory = {pid: _memory_of(pid, resident[pid]) for pid in ours if pid in resident}
    total = sum(memory.values())
    starved = _starved(total)
    if starved:
        ceiling = min(ceiling, limits._total_memory() // 4)
    if total > ceiling * RELIEF_SHARE:
        _relieve(total, ceiling)
    stoppable = _tree(roots, children) - {os.getpid()} - _SPARED
    used = {pid: size for pid, size in memory.items() if pid in stoppable}
    if total <= ceiling or not used:
        return None
    biggest = _victim(used, children)
    why = (f"decompdecomp was using {total / (1 << 30):.0f} GB of memory, over its limit of {ceiling / (1 << 30):.0f} GB"
           + (" while the computer was nearly out of it" if starved else ""))
    _STOPPED[biggest] = why
    try:
        os.kill(biggest, signal.SIGKILL)
    except OSError:
        _STOPPED.pop(biggest, None)
        return None
    log.warning("%s: stopped its biggest worker process (pid %d, %d MB).", why, biggest, used[biggest] >> 20)
    return biggest


def _run() -> None:
    while True:
        time.sleep(CHECK_SECONDS if _ROOTS else IDLE_CHECK_SECONDS)
        try:
            # a killed process stays in a snapshot for a moment: look again only once that one is stale
            if check() is not None:
                time.sleep(2)
            with _LOCK:
                _ROOTS[:] = [root for root in _ROOTS if root.poll() is None]
        except Exception:  # noqa: BLE001 - one bad look must not end the ceiling
            log.exception("Memory ceiling check failed")
