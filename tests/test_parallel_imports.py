"""Importing several games at once: how many run, what Stop does, and that two never collide."""

import threading
import time
from types import SimpleNamespace

import pytest

from decompnet.app import parallel_imports


def job_log():
    lines, snapshots, cancel = [], [], threading.Event()

    def check_cancel():
        if cancel.is_set():
            raise RuntimeError("stopped")

    def log(line):
        check_cancel()
        lines.append(line)

    def progress(value):
        check_cancel()
        snapshots.append(value)
    log.progress, log.check_cancel, log.cancel_event = progress, check_cancel, cancel
    return log, lines, snapshots


def until(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "waited 10 s"
        time.sleep(0.01)


@pytest.fixture
def net(tmp_path):
    return SimpleNamespace(workspace=tmp_path, store=SimpleNamespace(one=lambda *_: None))


def test_a_batch_runs_as_many_as_the_limit_says_and_follows_a_change():
    log, lines, snapshots = job_log()
    limit, running, most = [2], set(), []
    release, lock = threading.Event(), threading.Lock()

    def work(i, line):
        with lock:
            running.add(i)
            most.append(len(running))
        line("splitting")
        line.progress({"phase": "Drafting", "done": 1, "total": 4})
        release.wait(10)
        with lock:
            running.discard(i)
        return i * 10

    results = []
    batch = threading.Thread(target=lambda: results.extend(
        parallel_imports.run_batch(list("abcde"), work, lambda: limit[0], log)))
    batch.start()
    until(lambda: running == {0, 1})
    time.sleep(3 * parallel_imports.POLL_SECONDS)
    assert running == {0, 1}
    until(lambda: snapshots and [g["step"] for g in snapshots[-1]["games"]] == ["Drafting (1 / 4)"] * 2)
    assert (snapshots[-1]["done"], snapshots[-1]["total"]) == (0, 5)
    limit[0] = 3
    until(lambda: running == {0, 1, 2})
    release.set()
    batch.join(10)
    assert results == [0, 10, 20, 30, 40] and max(most) == 3
    assert "a: splitting" in lines


def test_stop_ends_the_running_games_before_the_batch_and_starts_no_more():
    log, _, _ = job_log()
    started, ended = [], []

    def work(i, line):
        started.append(i)
        try:
            while True:
                line.check_cancel()
                time.sleep(0.01)
        finally:
            time.sleep(0.1)
            ended.append(i)

    threading.Timer(0.2, log.cancel_event.set).start()
    with pytest.raises(RuntimeError, match="stopped"):
        parallel_imports.run_batch(list("abcd"), work, lambda: 2, log)
    assert sorted(started) == sorted(ended) == [0, 1]


def test_another_copy_of_a_game_waits_for_the_first(net):
    log, lines, _ = job_log()
    order = []

    def second():
        with parallel_imports.claim(net, "aa", log):
            order.append("second")
    with parallel_imports.claim(net, "aa"):
        thread = threading.Thread(target=second)
        thread.start()
        until(lambda: lines)
        with parallel_imports.claim(net, "bb"):  # another game doesn't wait
            order.append("other")
        order.append("first")
    thread.join(10)
    assert order == ["other", "first", "second"]


def test_a_waiting_copy_can_be_stopped(net):
    log, _, _ = job_log()
    threading.Timer(0.1, log.cancel_event.set).start()
    with parallel_imports.claim(net, "aa"), pytest.raises(RuntimeError, match="stopped"), \
            parallel_imports.claim(net, "aa", log):
        pass


def test_two_games_of_one_title_get_names_of_their_own_before_either_has_a_folder(net):
    names = []

    def other():
        with parallel_imports.claim(net, "bb"):
            names.append(parallel_imports.free_slug(net, "zelda"))
    with parallel_imports.claim(net, "aa"):
        names.append(parallel_imports.free_slug(net, "zelda"))
        thread = threading.Thread(target=other)
        thread.start()
        thread.join(10)
    assert names == ["zelda", "zelda-2"]
    assert parallel_imports.free_slug(net, "zelda") == "zelda"  # (neither left a folder: free again)


def test_two_real_imports_run_side_by_side(tmp_path):
    """The demo game twice (one the same, one changed in its padding): one project each, never three."""
    import json
    from pathlib import Path

    from decompnet.app import support
    from decompnet.app.engine import RomNetwork

    demo = support.static_file("demo/demo-quest-64.z64")
    if demo is None:
        pytest.skip("needs the demo ROM")
    rom = demo if isinstance(demo, bytes) else Path(demo).read_bytes()
    files = {"a.z64": rom, "copy.z64": rom, "changed.z64": rom[:-1] + bytes([rom[-1] ^ 1])}
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    home = tmp_path / "home"
    (home / ".decomp").mkdir(parents=True)
    net = RomNetwork(home / ".decomp" / "decomp.db", home)
    log, _, _ = job_log()
    names = list(files)
    slugs = parallel_imports.run_batch(names, lambda i, line: net.import_rom(
        tmp_path / names[i], confirmed=True, name=names[i], log=line), lambda: 3, log)
    assert slugs[0] == slugs[1] != slugs[2]
    sha1s = [json.loads(p["config"])["rom"]["sha1"] for p in net.project_rows()]
    assert len(sha1s) == len(set(sha1s)) == 2
