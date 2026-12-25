"""A project's source files keep their bytes through the fork engine's trials (forks/source_text.py), and the app's
own git commits are bounded, hook-free and checked (ForkProject.git, ForkProject.commit)."""
from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from decompnet.app import forkengine, trial_journal
from decompnet.forks import source_text
from decompnet.forks.project import ForkProject

SJIS = "// 日本語のコメント\r\nconst char *s = \"テスト\";\r\nint f(void) { return 1; }\r\n".encode("cp932")
LATIN = b"// caf\xe9 \x81\x00\nint f(void) { return 1; }\n"  # neither UTF-8 nor Shift-JIS


def test_a_shift_jis_file_with_crlf_reads_as_its_text_and_writes_back_as_its_bytes():
    text = source_text.decode(SJIS)
    assert "日本語のコメント" in text and "\r" not in text
    assert source_text.form(SJIS) == ("cp932", "\r\n")
    assert source_text.encode(text) == SJIS
    changed = text.replace("return 1", "return 2")
    assert type(changed) is str
    assert source_text.encode(changed, SJIS) == SJIS.replace(b"return 1", b"return 2")
    # what Shift-JIS can't spell is written as UTF-8 rather than lost or refused
    assert "é".encode() in source_text.encode(text + "// é\n", SJIS)


def test_bytes_no_encoding_explains_still_come_back():
    text = source_text.decode(LATIN)
    assert source_text.form(LATIN)[0] == "latin-1"
    assert source_text.encode(text.replace("return 1", "return 2"), LATIN) == LATIN.replace(b"return 1", b"return 2")


def test_utf8_text_is_what_it_always_was():
    raw = "// é\nint f(void);\n".encode()
    assert source_text.decode(raw) == "// é\nint f(void);\n"
    assert source_text.encode("int g;\n", raw) == b"int g;\n"
    assert source_text.encode("int g;\n") == f"int g;{os.linesep}".encode()  # a new file, as text mode writes it


@pytest.mark.parametrize("raw", [SJIS, LATIN, b"mixed\r\nline\nends\r\n", b"\xef\xbb\xbfint bom;\n"])
def test_a_trial_that_is_not_kept_leaves_the_file_byte_for_byte(tmp_path, raw):
    path = tmp_path / "game.c"
    path.write_bytes(raw)
    before = source_text.read(path)
    forkengine._rewrite(path, before + "int trial(void) { return 0; }\n")
    assert path.read_bytes() != raw
    forkengine._rewrite(path, before)
    assert path.read_bytes() == raw


def test_a_trial_left_by_a_stopped_process_is_put_back_byte_for_byte(tmp_path, monkeypatch):
    path, folder = tmp_path / "game.c", tmp_path / "trials"
    path.write_bytes(SJIS)
    before = source_text.read(path)
    after = before + "int trial;\n"

    @trial_journal.journaled
    def trial():
        forkengine._rewrite(path, after)
        trial_journal.note(folder, path, before, after)
        # the process "dies" here: its note stays, naming a process that isn't running
        monkeypatch.setattr(trial_journal, "_alive", lambda pid, started: False)
        assert trial_journal.recover(folder, forkengine._rewrite) == [path]

    trial()
    assert path.read_bytes() == SJIS


def _repo(tmp_path):
    if not shutil.which("git"):
        pytest.skip("needs git")
    root = tmp_path / "project"
    (root / "src").mkdir(parents=True)

    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "Test")
    (root / "src/a.c").write_text("int a;\n")
    git("add", ".")
    git("commit", "-q", "-m", "first")
    fp = object.__new__(ForkProject)  # git and commit read only the root
    fp.root = root
    return fp, root, git


def test_the_apps_commit_runs_no_hook_and_asks_for_no_signature(tmp_path):
    fp, root, git = _repo(tmp_path)
    hook = root / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    git("config", "commit.gpgsign", "true")
    git("config", "gpg.program", "false")  # a signing program that always fails
    (root / "src/a.c").write_text("int a = 1;\n")
    assert fp.commit(["src/a.c"], "Match a") == (True, "")
    assert fp.git("log", "-1", "--format=%s")[1] == "Match a"


def test_a_commit_git_could_not_make_says_so(tmp_path):
    fp, root, _ = _repo(tmp_path)
    (root / "src/a.c").write_text("int a = 2;\n")
    (root / ".git/index.lock").write_text("")  # another git "running"
    ok, out = fp.commit(["src/a.c"], "Match a")
    assert ok is False and "index.lock" in out
    (root / ".git/index.lock").unlink()
    assert fp.commit(["src/a.c"], "Match a")[0] is True
    assert fp.commit(["src/a.c"], "Match a again")[0] is True, "nothing to commit is not a failure"
    assert fp.git("log", "-1", "--format=%s")[1] == "Match a"
    (root / "src/new.c").write_text("int n;\n")
    (root / ".gitignore").write_text("new.c\n")
    assert fp.commit(["src/new.c"], "Add n")[0] is False, "a file git ignores was not committed"


def test_no_checkout_is_neither_committed_nor_a_failure(tmp_path):
    fp = object.__new__(ForkProject)
    fp.root = tmp_path
    assert fp.commit(["a.c"], "x")[0] is None


def test_git_never_waits_for_a_person_or_past_its_time(tmp_path, monkeypatch):
    fp, _, _ = _repo(tmp_path)
    seen = {}

    def run(argv, **kwargs):
        seen.update(kwargs)
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    monkeypatch.setattr("decompnet.forks.project._git_env", lambda root: None)
    monkeypatch.setattr(subprocess, "run", run)
    ok, out = fp.git("commit", "-m", "x", timeout=3)
    assert not ok and "didn't finish in 3 s" in out
    assert seen["stdin"] is subprocess.DEVNULL and seen["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_a_failed_commit_is_not_reported_as_committed(tmp_path, caplog):
    fp, root, _ = _repo(tmp_path)
    engine = object.__new__(forkengine.ForkEngine)
    import collections
    import threading
    engine._git_locks = collections.defaultdict(threading.Lock)
    (root / "src/a.c").write_text("int a = 3;\n")
    (root / ".git/index.lock").write_text("")
    assert engine._commit(dict(id=1, slug="game"), fp, "src/a.c", "Match a") is False
    assert "git didn't commit src/a.c" in caplog.text
    (root / ".git/index.lock").unlink()
    assert engine._commit(dict(id=1, slug="game"), fp, "src/a.c", "Match a") is True
