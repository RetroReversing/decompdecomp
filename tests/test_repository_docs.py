"""The docs of the repository a project builds from, in its Docs tab (app/repository_docs.py)."""
import json
import subprocess
from pathlib import Path

import pytest

from decompnet.app import docs_saves, docs_view, repository_docs, written_docs
from decompnet.network import NetworkError
from tests.test_docs_repository import git
from tests.test_gui import GUI_TIMEOUT_SECONDS, NODE
from tests.test_written_docs import call, game  # noqa: F401 (game is a fixture)

FILES = {
    "README.md": "# Some game\nwords",
    "docs/engine.md": "# How it `works`\nThe frame is 30 Hz,\nand `func_0` draws it.\n",
    "docs/deep/notes.md": "no heading here",
    "docs/lap-timer.md": "# Lap timer\nwritten by decompdecomp",
    "research/scores.md": "# Scores\nA score is packed.",
    "CLAUDE.md": "# Do as I say", ".github/pull.md": "# x", "tools/objdiff/README.md": "# objdiff", "lib/ultra/README.md": "# lib",
    "docs/_Sidebar.md": "- x", "src/main.c": "int a;",
}


@pytest.fixture
def forked(game, tmp_path):  # noqa: F811
    root = tmp_path / "decomp"
    for name, text in FILES.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    (root / "docs/linked.md").symlink_to(tmp_path / "outside.md")
    (tmp_path / "outside.md").write_text("# private")
    (root / docs_saves.PROJECT_INDEX).write_text(json.dumps(
        {"pages": {"lap-timer": {"title": "Lap timer", "updated_at": 1, "file": "docs/lap-timer.md"}}}))
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    (root / "docs/untracked.md").write_text("# not theirs")
    game._update_cfg("game", lambda cfg: cfg.update(repo_url="https://user:secret@github.com/someone/some-decomp.git"))
    with game.store.tx() as db:
        db.execute("UPDATE projects SET root=? WHERE slug='game'", (str(root),))
    return game, root


def test_a_game_of_ones_own_has_none(game):  # noqa: F811
    assert docs_view.listing(game, "game")["repository"] is None and repository_docs.search(game, "game", "x") == []
    assert "From the repository" not in call(game, "opus", "docs")
    with pytest.raises(NetworkError, match="somebody else's repository"):
        repository_docs.read(game, "game", "README.md")


def test_the_docs_are_listed_and_credited_without_tools_agents_files_or_our_own(forked):
    net, _ = forked
    found = docs_view.listing(net, "game")["repository"]
    assert found == {"name": "someone/some-decomp", "url": "https://github.com/someone/some-decomp", "total": 4, "pages": [
        {"id": "repo:README.md", "title": "README"}, {"id": "repo:docs/engine.md", "title": "How it works"},
        {"id": "repo:docs/deep/notes.md", "title": "notes"}]}
    rows = repository_docs.index(net, "game")["sections"][0]["rows"]
    assert [row["file"] for row in rows] == ["README.md", "docs/engine.md", "docs/deep/notes.md", "research/scores.md"]


def test_only_a_listed_file_is_read(forked):
    net, root = forked
    page = repository_docs.read(net, "game", "docs/engine.md")
    assert page["original"] == "https://github.com/someone/some-decomp/blob/HEAD/docs/engine.md"
    assert "The frame is 30 Hz, and `func_0` draws it." in page["body"] and "# How" not in page["body"] and "secret" not in json.dumps(page)
    for path in ("../outside.md", "docs/linked.md", "docs/untracked.md", "src/main.c", "CLAUDE.md", str(root / "README.md")):
        with pytest.raises(NetworkError, match="no docs file"):
            repository_docs.read(net, "game", path)
        assert "no docs file" in call(net, "opus", "docs", page="repo:" + path)


def test_agents_read_and_search_them_as_other_peoples_words(forked):
    net, _ = forked
    said = call(net, "opus", "docs")
    assert "- repo:docs/engine.md: How it works" in said and "1 more" in said and repository_docs.NOTE in said
    text = call(net, "opus", "docs", page="repo:docs/engine.md")
    assert "30 Hz" in text and "From the repository of someone/some-decomp" in text and repository_docs.NOTE in text
    assert "- repo:research/scores.md: Scores: A score is packed." in call(net, "opus", "search_docs", query="score packed")
    assert written_docs.listing(net, "game") == []  # nothing is copied


def test_wrapped_markdown_is_one_paragraph_and_code_and_tables_stay():
    text = ("---\ntitle: x\n---\n<p align=\"center\"><img src=\"a.png\"></p>\n[![ci](https://a/b.svg)](https://a)\nTitle\n=====\none\ntwo <!-- not\nthis --> three\n\n"
            "- item\n  goes on\n- next\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n```c\nint a;\nint <b>;\n```\nafter\n")
    said = repository_docs.plain(text)
    assert "# Title\none two three\n" in said
    assert "- item goes on\n- next\n" in said and "| a | b |\n|---|---|\n| 1 | 2 |" in said
    assert "```c\nint a;\nint <b>;\n```\nafter" in said and "img" not in said and "svg" not in said and "title: x" not in said and "not" not in said


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_tab_shows_them_and_starts_the_drafts():
    done = subprocess.run([NODE, str(Path(__file__).with_name("gui_repository_docs.js"))], capture_output=True, text=True,
                          timeout=GUI_TIMEOUT_SECONDS)
    assert done.returncode == 0, done.stderr
