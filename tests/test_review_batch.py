"""Small holes a review of the app found: a forbidden folder spelled in another case, Stop not reaching a job that
only reports progress, and a pause that outlived its project."""
from __future__ import annotations

import threading
import time

import pytest

from decompnet import network as network_module
from decompnet.app import progress
from decompnet.app.support import Jobs
from decompnet.forks import project as fork_project
from decompnet.forks.project import ForkError, ForkProject


def _project(root):
    fp = object.__new__(ForkProject)  # safe_path reads only the root
    fp.root = root
    return fp


@pytest.mark.parametrize("rel", ["Build/gen.h", "TOOLS/x.h", "ASM/macros.inc", "src/Config/a.c", ".Decomp-WTF/a.h"])
def test_a_forbidden_folder_in_another_case_is_still_forbidden_on_a_case_blind_disk(tmp_path, monkeypatch, rel):
    fp = _project(tmp_path)
    monkeypatch.setattr(fork_project, "_case_blind", lambda root: True)
    with pytest.raises(ForkError, match="may only edit"):
        fp.safe_path(rel, write=True)
    assert fp.safe_path("src/Game/a.c", write=True) == tmp_path.resolve() / "src/Game/a.c"
    with pytest.raises(ForkError, match="isn't readable"):
        fp.safe_path(".GIT/config")
    # where names differ by case, `Build/` is a folder of its own, as before
    monkeypatch.setattr(fork_project, "_case_blind", lambda root: False)
    assert fp.safe_path(rel.rsplit("/", 1)[0] + "/a.c", write=True).name == "a.c"
    assert fp.safe_path(".GIT/config").name == "config"


def test_case_blindness_is_asked_of_the_disk(tmp_path):
    root = (tmp_path / "Game").resolve()
    root.mkdir()
    fork_project._case_blind.cache_clear()
    assert fork_project._case_blind(root) == (tmp_path / "gAME").exists()


def test_stop_reaches_a_job_that_only_reports_progress():
    jobs = Jobs()
    started = threading.Event()

    def work(log):
        started.set()
        for step in range(2000):  # (ends by itself, so a regression fails instead of hanging)
            log.progress({"done": step})
            time.sleep(0.005)
        return "ran to the end"

    jid = jobs.start("test", work, cancel_message="Stopped.")
    assert started.wait(2)
    assert jobs.cancel(jid)
    deadline = time.time() + 5
    while jobs.jobs[jid]["state"] == "running" and time.time() < deadline:
        time.sleep(0.01)
    job = jobs.jobs[jid]
    assert job["state"] != "running" and job["result"] != "ran to the end", job
    assert "Stopped." in str(job["error"])


def test_forgetting_a_project_drops_its_pause(tmp_path):
    net = network_module.Network(tmp_path / "prog.db")
    try:
        prog = progress.Progress(net)
        prog.pause("game")
        prog.last_write["game"] = prog.publish_tried["game"] = 1.0
        prog.forget("game", 1)
        prog._check_paused("game")  # a game imported under the same slug isn't paused
        assert "game" not in prog.last_write and "game" not in prog.publish_tried
    finally:
        net.store.close_readers()
        net.store.conn.close()
