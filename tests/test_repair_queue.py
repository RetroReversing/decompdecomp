"""The list of repairs matchers leave for builders (.claude/skills/match-function/scripts/repair_queue.py)."""
import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "match-function" / "scripts" / "repair_queue.py"


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setenv("DECOMP_REPAIR_REQUESTS", str(tmp_path / "requests"))
    spec = importlib.util.spec_from_file_location("repair_queue", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.real_check = module.check
    monkeypatch.setattr(module, "check", lambda args, out: (False, "Checked at filing:\nnot answered"))
    return module


def add(queue, tmp_path, title, capsys):
    report, before = tmp_path / "report.md", tmp_path / "work.c"
    report.write_text(f"why: {title}\n")
    before.write_text("int f(void) { return 1; }\n")
    assert queue.main(["add", "--project", "demo", "--function", "f", "--title", title, "--report", str(report),
                       "--before", str(before)]) == 0
    return capsys.readouterr().out


def test_builders_take_requests_oldest_first_and_each_goes_to_one(queue, tmp_path, capsys):
    first = add(queue, tmp_path, "first", capsys).split()[1].rstrip(":")
    add(queue, tmp_path, "second", capsys)
    assert "already asks for this" in add(queue, tmp_path, "first", capsys)
    (tmp_path / "work.c").unlink()  # the matcher's folder goes with its session; the request keeps its own copy
    assert queue.main(["take", "one"]) == 0
    out = capsys.readouterr().out
    assert "why: first" in out and Path(out.split("before: ")[1].strip()).read_text().startswith("int f")
    assert queue.main(["take", "two"]) == 0 and "why: second" in capsys.readouterr().out
    assert queue.main(["take", "three"]) == queue.NONE_WAITING
    assert queue.main(["done", first, "--pr", "https://example.invalid/1"]) == 0
    capsys.readouterr()
    queue.main(["list"])
    out = capsys.readouterr().out
    assert "0 repair requests waiting, 1 being built" in out and "first" not in out
    queue.main(["list", "--all"])
    assert "done https://example.invalid/1" in capsys.readouterr().out


def test_a_request_goes_back_when_its_builder_gives_up_or_never_finishes(queue, tmp_path, capsys):
    name = add(queue, tmp_path, "first", capsys).split()[1].rstrip(":")
    queue.main(["take", "one"])
    assert queue.main(["back", name]) == 0 and queue.main(["take", "two"]) == 0
    request = queue.get(name)
    assert request["builder"] == "two"
    queue.save(dict(request, taken=time.time() - queue.TAKEN_SECONDS - 1))
    assert queue.main(["take", "three"]) == 0 and queue.get(name)["builder"] == "three"
    assert queue.main(["drop", name, "--why", "a family has it"]) == 0
    assert queue.main(["take", "four", name]) == queue.NONE_WAITING


def test_an_empty_report_is_refused(queue, tmp_path):
    (tmp_path / "empty.md").write_text("\n")
    with pytest.raises(SystemExit, match="is empty"):
        queue.main(["add", "--project", "p", "--function", "f", "--title", "t", "--report", str(tmp_path / "empty.md")])


def test_sorted_requests_are_taken_by_kind_and_together(queue, tmp_path, capsys):
    ids = [add(queue, tmp_path, title, capsys).split()[1].rstrip(":") for title in ("one", "two", "three", "four")]
    rows = [{"id": ids[0], "kind": "app"}, {"id": ids[1], "kind": "engine", "needs": "count_uses", "shape": "a"},
            {"id": ids[2], "kind": "rule", "needs": "", "shape": "b"}, {"id": ids[3], "kind": "engine", "needs": "count_uses", "shape": "c"}]
    path = tmp_path / "sorted.jsonl"
    path.write_text("\n".join(map(json.dumps, [*rows, {"id": "nobody", "kind": "app"}])))
    with pytest.raises(SystemExit, match="nothing was changed"):
        queue.main(["sort", str(path)])
    assert "kind" not in queue.get(ids[0])
    path.write_text("\n".join(map(json.dumps, rows)))
    assert queue.main(["sort", str(path)]) == 0
    capsys.readouterr()
    queue.main(["list"])
    assert "waiting by kind: 1 app, 1 rule, 2 engine" in capsys.readouterr().out
    queue.main(["groups"])
    assert capsys.readouterr().out.split() == ["2", "count_uses", "(engine):", ids[1], ids[3]]
    assert queue.main(["take", "me", "--kind", "rule"]) == 0 and queue.get(ids[2])["builder"] == "me"
    assert queue.main(["take", "me", "--kind", "rule"]) == queue.NONE_WAITING
    capsys.readouterr()
    assert queue.main(["take", "me", ids[1]]) == 0
    assert "take me --group count_uses" in capsys.readouterr().out
    assert queue.main(["back", ids[1]]) == 0
    assert queue.main(["take", "you", "--group", "count_uses"]) == 0
    assert [queue.get(name)["builder"] for name in ids] == ["", "you", "me", "you"]


def filing(queue, tmp_path, capsys, *more):
    (tmp_path / "report.md").write_text("why: a shape\n")
    (tmp_path / "work.c").write_text("int f(void) { return 1; }\n")
    code = queue.main(["add", "--project", "demo", "--function", "f", "--title", "a shape", "--report",
                       str(tmp_path / "report.md"), "--before", str(tmp_path / "work.c"), *more])
    return code, capsys.readouterr().out


def test_a_request_todays_families_answer_is_not_filed_unless_the_matcher_insists(queue, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(queue, "check", lambda args, out: (True, "already answered: rule:x from before.c scores 0"))
    code, out = filing(queue, tmp_path, capsys)
    assert code == queue.ANSWERED and "rule:x" in out and "not filed" in out and not queue.requests()
    code, out = filing(queue, tmp_path, capsys, "--anyway")
    assert code == 0 and len(queue.requests()) == 1


def test_a_check_that_could_not_run_still_files_and_says_so(queue, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(queue, "check", queue.real_check)
    monkeypatch.setattr(queue, "checker", lambda: str(tmp_path / "no-such-python"))
    monkeypatch.setattr(queue.shutil, "which", lambda name: None)
    code, out = filing(queue, tmp_path, capsys)
    assert code == 0 and "Not checked at filing" in out
    (folder,) = [queue.root() / r["id"] for r in queue.requests()]
    assert "Not checked at filing" in (folder / "report.md").read_text()


@pytest.mark.parametrize("script, answered, said", [
    ("print('already answered: x'); raise SystemExit(3)", True, "already answered: x"),
    ("print('not answered')", False, "Checked at filing"),
    ("raise RuntimeError('boom')", False, "Not checked at filing"),
    ("import time; time.sleep(60)", False, "no answer within"),
])
def test_the_checks_exit_says_whether_to_file(queue, tmp_path, monkeypatch, script, answered, said):
    stub = tmp_path / "python"
    stub.write_text(f"#!{sys.executable}\n{script}\n")
    stub.chmod(0o755)
    monkeypatch.setattr(queue, "checker", lambda: str(stub))
    monkeypatch.setattr(queue.shutil, "which", lambda name: None)
    monkeypatch.setattr(queue, "CHECK_SECONDS", 1)
    monkeypatch.setattr(queue, "CHECK_GRACE", 4)
    args = argparse.Namespace(project="demo", function="f", before=None, after=None)
    found, words = queue.real_check(args, tmp_path / "out.c")
    assert found is answered and said in words


def test_the_check_runs_with_the_sessions_python_though_the_shell_lost_its_environment(queue, tmp_path, monkeypatch):
    scripts = tmp_path / "session" / "repo" / ".claude" / "skills" / "match-function" / "scripts"
    scripts.mkdir(parents=True)
    python = tmp_path / "session" / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.delenv("UV_PROJECT_ENVIRONMENT", raising=False)
    monkeypatch.setattr(queue, "__file__", str(scripts / "repair_queue.py"))
    assert queue.checker() == queue.sys.executable  # (a folder called venv beside some checkout is not a session's)
    (tmp_path / "session" / "connection.json").write_text("{}")
    assert queue.checker() == str(python.resolve())
