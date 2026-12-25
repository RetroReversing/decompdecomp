"""The Docs tab's written pages: the user's and the agents' own, their links, who may change what, and their saves."""
import json
import subprocess
from pathlib import Path

import pytest

from decompnet.app import docs_saves, docs_view, rebuildable_repository, repository_progress, saves, tools, written_docs
from decompnet.app.engine import RomNetwork
from decompnet.network import NetworkError
from tests.test_gui import GUI_TIMEOUT_SECONDS, NODE
from tests.test_loading import tiny_game


def home(path):
    path.mkdir(exist_ok=True)
    net = RomNetwork(path / "docs.db", path)
    tiny_game(net, functions=4)
    with net.project_store("game").tx() as db:
        db.execute("UPDATE functions SET asm='jr $ra', rom_offset=vram-0x100000")
    return net


@pytest.fixture
def game(tmp_path, monkeypatch):
    net = home(tmp_path / "one")
    net.save_folder = tmp_path / "progress"
    net.save_folder.mkdir()
    (net.save_folder / saves.MANIFEST).write_text(json.dumps({"functions": {}, "headers": {}}))
    monkeypatch.setattr(saves, "default_folder", lambda net_, slug: net_.save_folder)
    yield net
    net.store.close_readers()
    net.store.conn.close()


def call(net, who, tool, **args):
    return tools.call(net, net.local_agent(who)[0], "game", tool, args)


def rename(net, old, new):
    with net.project_store("game").tx() as db:
        db.execute("UPDATE functions SET name=? WHERE name=?", (new, old))


def test_a_project_without_pages_is_only_read(game):
    assert docs_view.listing(game, "game")["written"] == [] and written_docs.search(game, "game", "lap") == []
    fn = game.project_store("game").one("SELECT * FROM functions WHERE name='func_0'")
    assert written_docs.brief(game, game.project_row("game"), fn) == []
    assert not written_docs._ready(game.project_store("game"))


def test_a_page_follows_a_rename_and_is_named_where_its_function_is(game):
    call(game, "opus", "write_doc", title="Lap timer", text="[[func_0]] adds the time. See `x` and [[func_1]].", topic="mechanics")
    rename(game, "func_0", "Race_AddLap")
    page = written_docs.read(game, "game", "lap-timer")
    assert page["body"].startswith("[[Race_AddLap]]") and page["cites"]["Race_AddLap"] == {"kind": "function"}
    assert docs_view.documented_in(game, "game", "Race_AddLap")["pages"][0] == {
        "page": "doc:lap-timer", "title": "Lap timer", "what": "written about it"}
    fn = game.project_store("game").one("SELECT * FROM functions WHERE name='Race_AddLap'")
    brief = "\n".join(written_docs.brief(game, game.project_row("game"), fn))
    assert 'docs(page="lap-timer")' in brief and "adds the time" not in brief  # its name, never its text
    assert "Lap timer" in game._brief(fn, None, "FUNCTION")


def test_an_agents_page_must_point_at_code_that_exists(game):
    assert "link the functions" in call(game, "opus", "write_doc", title="Physics", text="It bounces.")
    assert "func_99" in call(game, "opus", "write_doc", title="Physics", text="[[func_99]] bounces.")
    assert "no page" in call(game, "opus", "write_doc", title="Physics", text="[[func_1]], [[page:nowhere]]")
    assert docs_view.listing(game, "game")["written"] == []


def test_an_agent_replaces_only_the_version_it_read_and_never_a_page_the_user_keeps(game):
    write = dict(title="Track files", text="[[func_1]] reads them.", topic="formats")
    assert "revision 1" in call(game, "opus", "write_doc", **write)
    assert "exists, at revision 1" in call(game, "gpt", "write_doc", **write)
    assert "revision 2" in call(game, "gpt", "write_doc", **write | {"text": "[[func_1]] unpacks them."}, page="track-files", revision=1)
    written_docs.save(game, "game", "Track files", "Mine now, [[func_1]].", "formats", "track-files", 2, open_to_agents=False)
    assert "Only the user" in call(game, "gpt", "write_doc", **write, page="track-files", revision=3)
    assert "Only the user changes" in call(game, "gpt", "docs", page="track-files")
    written_docs.delete(game, "game", "track-files")
    assert "deleted" in call(game, "gpt", "write_doc", **write)


def test_every_version_comes_back_and_a_stale_edit_is_refused(game):
    for revision, text in enumerate(("one", "two")):
        written_docs.save(game, "game", "Intro", text, page="intro" if revision else "", revision=revision)
    with pytest.raises(NetworkError, match="while you were editing"):
        written_docs.save(game, "game", "Intro", "three", page="intro", revision=1)
    with pytest.raises(NetworkError, match="already a page"):
        written_docs.save(game, "game", "Intro", "again")
    assert written_docs.restore(game, "game", "intro", 1)["body"] == "one"
    written_docs.delete(game, "game", "intro")
    assert docs_view.listing(game, "game")["written"] == []
    assert written_docs.restore(game, "game", "intro")["body"] == "one"
    assert [v["body"] for v in written_docs.history(game, "game", "intro")["versions"]] == ["one", "one", "two", "one"]


def test_agents_find_what_is_written_and_what_was_recorded(game):
    call(game, "opus", "write_doc", title="Lap timer", text="Intro.\n\n[[func_0]] counts the hundredths.", topic="mechanics")
    assert "hundredths" in call(game, "gpt", "search_docs", query="lap HUNDREDTHS")
    listed = call(game, "gpt", "docs")
    assert "lap-timer: Lap timer (Game mechanics)" in listed and "compilers" in listed
    assert "4 functions: func_0" in call(game, "gpt", "docs", page="compilers")
    assert "compilers, Compilers used" in call(game, "gpt", "search_docs", query="func_2")  # built by the call before
    assert "0 matching" in call(game, "gpt", "docs", page="compilers", query="nosuchthing")
    assert "no Docs page" in call(game, "gpt", "docs", page="nope")


def test_only_helpers_that_read_whole_systems_are_offered_writing(game):
    matcher, polisher = game.local_agent("m")[0], game.local_agent("p")[0]
    game._agent_tool_tasks = {matcher.id: "matching", polisher.id: "polishing"}
    assert {"docs", "search_docs"} <= set(tools.project_tools(game, "game", matcher))
    assert "write_doc" not in tools.project_tools(game, "game", matcher)
    assert "write_doc" in tools.project_tools(game, "game", polisher)


def test_pages_are_markdown_in_the_save_and_open_on_another_computer(game, tmp_path):
    call(game, "opus", "write_doc", title="Lap timer", text="[[func_0]] counts.", topic="mechanics")
    folder = game.save_folder
    assert (folder / "docs/lap-timer.md").read_text() == "# Lap timer\n\n[[func_0]] counts.\n"
    owned = repository_progress.owned({"functions": {}, "headers": {}}, folder)
    assert {"docs.json", "docs/lap-timer.md"} <= owned
    assert rebuildable_repository.public("progress/docs/lap-timer.md") and rebuildable_repository.public("progress/docs.json")
    assert not rebuildable_repository.public("progress/docs/game.z64")
    other = home(tmp_path / "two")
    assert docs_saves.restore(other, "game", folder, lambda _: None) == 1
    page = written_docs.read(other, "game", "lap-timer")
    assert (page["author"], page["topic"], page["cites"]) == ("opus", "mechanics", {"func_0": {"kind": "function"}})
    assert docs_saves.restore(other, "game", folder, lambda _: None) == 0  # nothing new


def test_saving_takes_in_what_a_teammate_or_an_editor_changed_first(game, tmp_path):
    written_docs.save(game, "game", "Intro", "first")
    other = home(tmp_path / "two")
    other.save_folder = game.save_folder
    docs_saves.publish(other, "game")
    written_docs.save(other, "game", "Intro", "a teammate's", page="intro", revision=1)
    written_docs.save(other, "game", "Tyres", "new")
    written_docs.save(game, "game", "Mine", "text")  # must not write the old Intro over the folder's
    assert written_docs.read(game, "game", "intro")["body"] == "a teammate's"
    assert (game.save_folder / "docs/tyres.md").is_file() and (game.save_folder / "docs/mine.md").is_file()
    (game.save_folder / "docs/tyres.md").write_text("# Tyres\n\nedited by hand\n")
    docs_saves.publish(game, "game")
    assert written_docs.read(game, "game", "tyres")["body"] == "edited by hand"
    written_docs.delete(game, "game", "tyres")
    assert not (game.save_folder / "docs/tyres.md").exists()
    docs_saves.publish(other, "game")
    assert [p["id"] for p in written_docs.listing(other, "game")] == ["intro", "mine"]


def test_a_broken_or_foreign_index_is_said_and_never_written_over(game):
    written_docs.save(game, "game", "Intro", "first")
    index = game.save_folder / docs_saves.INDEX
    for text, why in ((json.dumps({"pages": {"../x": {"updated_at": 1}}}), "Fix docs.json"),
                      (json.dumps({"game": "another", "pages": {"a": {"updated_at": 1}}}), "another game")):
        index.write_text(text)
        with pytest.raises(NetworkError, match=why):
            docs_saves.publish(game, "game")
        written_docs.save(game, "game", "Page " + why, "still saved in the app")
        assert index.read_text() == text


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_the_page_edits_and_links_written_pages():
    script = Path(__file__).with_name("gui_written_docs.js")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=GUI_TIMEOUT_SECONDS)
    assert done.returncode == 0, done.stderr
