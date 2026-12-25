"""The Docs pages in a project's repository (app/docs_saves.py, docs_markdown.py) and on the public progress page."""
import json
import subprocess

import pytest

from decompnet.app import (
    docs_markdown,
    docs_saves,
    docs_view,
    public_progress,
    rebuildable_repository,
    repository_progress,
    saves,
    view_cache,
    written_docs,
)
from decompnet.network import NetworkError
from tests.test_written_docs import game, home  # noqa: F401  (game: a fixture)


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def built(net, page="compilers", rows=({"name": "a|b <T>", "functions": ["func_0", "func_1", "operator new"]},)):
    """A generated page, as opening it in the Docs tab leaves it."""
    section = docs_view._section("Compilers", "What it was built with.", [("name", "Name", "text"), ("functions", "Functions", "fns")],
                                 list(rows))
    view_cache.save(net, net._project("game"), f"docs-{page}", {
        "id": page, "title": docs_view.PAGES[page][0], "about": "About.", "sections": [section], "unavailable": "", "built_at": 9e9})


@pytest.fixture
def full(game, tmp_path):  # noqa: F811
    """The game in a full repository: progress/ beside the build, on a branch, commits on."""
    root = tmp_path / "repo"
    (root / "progress" / "src").mkdir(parents=True)
    for name in ("build.json", "build.py"):
        (root / name).write_text("{}")
    (root / ".gitignore").write_text("/*\n!/progress/\n")  # as one made before docs/ was allowed
    (root / "progress" / saves.MANIFEST).write_text(json.dumps({"functions": {}, "headers": {}}))
    (root / "progress/src/func_0.c").write_text("void func_0(void) {}\n")
    game.save_folder = root / "progress"
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "t")
    git(root, "config", "user.email", "t@t")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    game._update_cfg("game", lambda cfg: cfg.update(auto_commit_matches=True, auto_commit_folder=str(root),
                                                    auto_commit_branch="refs/heads/main"))
    return game, root


def test_links_become_markdown_and_come_back_as_written():
    text = "[[a]] and [[page:b]], `[[a]]`, [[gone]]\n\n```c\n[[a]]\n```\n[x](https://e.x)"
    said = docs_markdown.linked(text, {"a": ("a", "../src/a (1).c"), "page:b": ("B [1]", "b.md")}.get)
    assert said.startswith('[a](../src/a%20%281%29.c "[[a]]") and [B \\[1\\]](b.md "[[page:b]]"), `[[a]]`, [[gone]]')
    assert "```c\n[[a]]\n```" in said
    assert docs_markdown.unlinked(said) == text


def test_a_link_leads_to_the_builds_file_once_the_build_has_the_function(full):
    """A push moves a match from progress/src/ into the build: links to the old place were dead on GitHub."""
    net, root = full
    written_docs.save(net, "game", "Lap timer", "[[func_0]] counts.")
    page = root / "docs/lap-timer.md"
    assert "(../progress/src/func_0.c " in page.read_text()
    (root / "src/main").mkdir(parents=True)
    (root / "src/main/func_0.c").write_text("void func_0(void) {}\n")
    (root / "build.json").write_text(json.dumps({"functions": [{"name": "func_0", "seg": "main"}]}))
    docs_saves.saved(net, "game", root / "progress")
    assert "(../src/main/func_0.c " in page.read_text()
    assert "[[func_0]] counts." in written_docs.read(net, "game", "lap-timer")["body"]  # the app's own is as written


def test_a_full_repository_has_its_docs_at_the_root_and_commits_them(full):
    net, root = full
    built(net)
    written_docs.save(net, "game", "Lap timer", "[[func_0]] counts, [[func_1]] doesn't. See [[page:compilers]].")
    page = (root / "docs/lap-timer.md").read_text()
    assert '[func\\_0](../progress/src/func_0.c "[[func_0]]") counts, [[func_1]] doesn\'t.' in page
    assert '[Compilers](compilers.md "[[page:compilers]]")' in page
    table = (root / "docs/compilers.md").read_text()
    assert "| a\\|b \\<T> | 3: [func\\_0](../progress/src/func_0.c \"[[func_0]]\"), `func_1`, `operator new` |" in table
    readme = (root / "docs/README.md").read_text()
    assert "[Lap timer](lap-timer.md)" in readme and "[Compilers](compilers.md)" in readme
    assert not (root / "progress/docs").exists()
    # nothing the user did to the tree is swept up, and an ignore file from before docs/ doesn't stop it
    (root / "build.py").write_text("edited")
    assert docs_saves.commit_pending(net, "game")
    assert set(git(root, "show", "--name-only", "--format=", "HEAD").split()) == {
        "docs/README.md", "docs/compilers.md", "docs/lap-timer.md", "progress/docs.json"}
    assert docs_saves.commit_pending(net, "game") is None
    written_docs.delete(net, "game", "lap-timer")
    assert docs_saves.commit_pending(net, "game")
    assert "docs/lap-timer.md" not in git(root, "ls-files") and "docs/compilers.md" in git(root, "ls-files")
    assert rebuildable_repository.public("docs/lap-timer.md") and not rebuildable_repository.public("docs/game.z64")
    assert "!/docs/*.md" in rebuildable_repository.ignore()


def test_an_edit_on_github_comes_back_with_its_links(full, tmp_path):
    net, root = full
    written_docs.save(net, "game", "Lap timer", "[[func_0]] counts.")
    page = root / "docs/lap-timer.md"
    page.write_text(page.read_text().replace("counts.", "counts laps."))
    docs_saves.publish(net, "game")
    assert written_docs.read(net, "game", "lap-timer")["body"] == "[[func_0]] counts laps."
    other = home(tmp_path / "two")
    assert docs_saves.restore(other, "game", root / "progress", lambda _: None) == 1
    assert written_docs.read(other, "game", "lap-timer")["body"] == "[[func_0]] counts laps."


def test_somebody_elses_file_in_docs_is_never_written_over(full):
    net, root = full
    (root / "docs").mkdir()
    for name in ("README.md", "tyres.md"):
        (root / "docs" / name).write_text("theirs")
    written_docs.save(net, "game", "Tyres", "ours")
    written_docs.save(net, "game", "Tyres", "ours, longer", page="tyres", revision=1)
    assert (root / "docs/tyres.md").read_text() == (root / "docs/README.md").read_text() == "theirs"
    assert (root / "docs/decompdecomp-tyres.md").read_text() == "# Tyres\n\nours, longer\n"
    assert "(decompdecomp-tyres.md)" in (root / "docs/decompdecomp-README.md").read_text()


def test_a_save_from_before_moves_to_the_root(full):
    """Format 1: the pages in progress/docs, their links as the app writes them."""
    net, root = full
    old = root / "progress/docs/lap-timer.md"
    old.parent.mkdir()
    old.write_text("# Lap timer\n\n[[func_0]] counts.\n")
    (root / "progress/docs.json").write_text(json.dumps({"format": 1, "pages": {"lap-timer": {
        "title": "Lap timer", "topic": "mechanics", "by": "opus", "updated_at": 5, "sha256": docs_saves._digest(old.read_text())}}}))
    git(root, "add", "-A", "-f", "progress")
    git(root, "commit", "-qm", "old")
    docs_saves.publish(net, "game")
    assert written_docs.read(net, "game", "lap-timer")["author"] == "opus"
    assert not old.exists() and (root / "docs/lap-timer.md").is_file()
    docs_saves.commit_pending(net, "game")
    assert "progress/docs/lap-timer.md" not in git(root, "ls-files") and "docs/lap-timer.md" in git(root, "ls-files")


def test_a_flat_save_made_into_a_full_repository_keeps_its_files(full):
    net, root = full
    flat = root.parent / "flat"
    flat.mkdir()
    (flat / saves.MANIFEST).write_text(json.dumps({"functions": {}, "headers": {}}))
    net.save_folder = flat
    written_docs.save(net, "game", "Lap timer", "It counts.")
    (flat / "docs").rename(root / "docs")
    (flat / "docs.json").rename(root / "docs.json")
    net.save_folder = root / "progress"
    docs_saves.publish(net, "game")
    assert sorted(p.name for p in (root / "docs").iterdir()) == ["README.md", "lap-timer.md"]
    assert not (root / "docs.json").exists() and (root / "progress/docs.json").is_file()


def test_a_checkpoint_holds_the_docs_at_the_root(full, monkeypatch):
    net, root = full
    written_docs.save(net, "game", "Lap timer", "It counts.")
    files, paths = docs_saves.capture(root / "progress", root, "HEAD")
    assert set(files) == paths == {"docs/README.md", "docs/lap-timer.md", "progress/docs.json"}
    assert "docs/lap-timer.md" not in repository_progress.owned({"functions": {}, "headers": {}}, root / "progress")


def test_a_decomps_own_repository_gets_a_commit_of_its_docs(game, tmp_path, monkeypatch):  # noqa: F811
    root = tmp_path / "decomp"
    (root / "docs").mkdir(parents=True)
    (root / "src").mkdir()
    (root / "docs/README.md").write_text("theirs")
    (root / "src/lap.c").write_text("")
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "t")
    git(root, "config", "user.email", "t@t")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    with game.store.tx() as db:
        db.execute("UPDATE projects SET root=?", (str(root),))
    with game.project_store("game").tx() as db:
        db.execute("UPDATE functions SET meta=? WHERE name='func_0'", (json.dumps({"source": "src/lap.c"}),))
    from decompnet.forks.project import ForkProject
    monkeypatch.setattr(game, "fork_slug", lambda slug: slug)
    monkeypatch.setattr(game, "is_rom", lambda proj: False)
    monkeypatch.setattr(game.forks, "get", lambda slug: (game._project(slug), ForkProject(root), {}))
    written_docs.save(game, "game", "Lap timer", "[[func_0]] counts.")
    assert '[func\\_0](../src/lap.c "[[func_0]]")' in (root / "docs/lap-timer.md").read_text()
    assert set(git(root, "show", "--name-only", "--format=", "HEAD").split()) == {
        "docs/decompdecomp-README.md", "docs/decompdecomp-docs.json", "docs/lap-timer.md"}
    # a pull brings a teammate's page
    with game.project_store("game").tx() as db:
        db.execute("DELETE FROM doc_pages")
    docs_saves.arrived(game, "game")
    assert written_docs.read(game, "game", "lap-timer")["body"] == "[[func_0]] counts."
    written_docs.delete(game, "game", "lap-timer")
    assert "docs/lap-timer.md" not in git(root, "ls-files") and (root / "docs/README.md").read_text() == "theirs"


def test_the_public_page_gets_the_docs_with_the_names(game, tmp_path, monkeypatch):  # noqa: F811
    built(game)
    monkeypatch.setattr(docs_markdown, "refresh", lambda *a: None)  # (built() stands for it)
    written_docs.save(game, "game", "Lap timer", "[[func_0]], see [[page:tyres]].", topic="mechanics")
    written_docs.save(game, "game", "Tyres", "text")
    repo = {"kind": "none"}
    monkeypatch.setattr(public_progress, "collect", lambda *a: ({"title": "G", "about": {}}, {}))
    monkeypatch.setattr(public_progress, "repository", lambda *a: repo)
    monkeypatch.setattr(public_progress, "details", lambda *a: {})
    monkeypatch.setattr(public_progress, "send_bundle", lambda *a: None)
    monkeypatch.setattr(public_progress, "rom_sha1", lambda *a: "")
    public_progress.configure(tmp_path, "game", published=True)
    data = public_progress.settings(tmp_path)
    public_progress._write(tmp_path / "public-progress.json", data | {"session": "s", "login": "me"})
    sent, refuse = [], []

    def post(url, session, body):
        if refuse and body.get("blob"):
            raise NetworkError("The progress page refused: Not an upload.") from refuse[0]
        sent.append(body)

    def publish():
        sent.clear()
        public_progress.publish(game, tmp_path, "game", lambda _: None, post=post)
        return [json.loads(b["blob"]["data"])["pages"] for b in sent if b.get("blob")]
    # a page from before it had Docs refuses them: everything else still goes, and they are tried again
    error = OSError()
    error.code = 400
    refuse.append(error)
    assert publish() == [] and sent[-1]["done"]
    refuse.clear()
    (pages,) = publish()
    assert [p["id"] for p in pages] == ["lap-timer", "tyres", "compilers"]
    assert pages[0]["body"] == "[[func_0]], see [[page:tyres]]." and pages[0]["pages"] == {"tyres": "Tyres"}
    assert "opus" not in json.dumps(pages) and publish() == []
    repo["kind"] = "private"
    assert publish() == [[]]  # taken down
    assert publish() == []
