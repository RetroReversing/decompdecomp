"""The writer (app/docs_writer.py): the helper that turns the facts the user kept into Docs pages."""
import json
from types import SimpleNamespace

import pytest

from decompnet.app import agent_metrics, agents, doc_facts, docs_saves, docs_writer, tool_policy, tools, written_docs
from decompnet.network import NetworkError
from tests.test_doc_facts import put
from tests.test_written_docs import call, game, home, rename  # noqa: F401 (game is a fixture)


def keep(net, *texts):
    """Kept facts about func_0, func_1, ..., numbered from 1."""
    for index, text in enumerate(texts):
        assert "Proposed" in call(net, "opus", "propose_doc", text=text, basis="assembly", evidence=f"[[func_{index}]] shows it.")
        doc_facts.decide(net, "game", index + 1, "keep")


def fact(net, number):
    return next(f for f in doc_facts.listing(net, "game") if f["id"] == number)


def test_only_kept_facts_whose_code_is_the_same_wait_for_the_writer(game):  # noqa: F811
    with pytest.raises(ValueError, match="nothing to do"):
        docs_writer.configure(game, "game", {"task": "docs"}, 1)
    keep(game, "Laps count up.", "Tyres wear with speed.")
    call(game, "opus", "propose_doc", text="Nobody looked at this one yet.", basis="guess", evidence="[[func_2]]")
    put(game, "func_1", target=b"\1" * 16)
    assert docs_writer.left(game, "game") == 1
    batch = call(game, "writer", "facts_to_write")
    assert "Laps count up." in batch and "func_0" in batch and "Tyres" not in batch and "Nobody" not in batch


def test_a_fact_is_written_up_only_by_a_page_that_links_its_code(game):  # noqa: F811
    keep(game, "Laps count up.", "Tyres wear with speed.")
    page = dict(title="Laps", topic="mechanics")
    assert "fact 2 cites [[func_1]]" in call(game, "writer", "write_doc", **page, text="[[func_0]] counts.", facts="1, 2")
    assert written_docs.listing(game, "game") == [] and docs_writer.left(game, "game") == 2  # nothing half done
    assert "Saved" in call(game, "writer", "write_doc", **page, text="[[func_0]] counts.", facts="1")
    assert (fact(game, 1)["written"], fact(game, 1)["page"]) == (True, "laps") and docs_writer.left(game, "game") == 1
    assert [f["id"] for f in written_docs.read(game, "game", "laps")["facts"]] == [1]
    again = call(game, "writer", "write_doc", title="More laps", text="[[func_0]] counts.", facts="1")
    assert "can't be written up" in again and len(written_docs.listing(game, "game")) == 1


def test_a_fact_left_off_says_why_and_the_user_can_send_it_back(game):  # noqa: F811
    keep(game, "Laps count up.")
    assert "Say why" in call(game, "writer", "leave_facts_off", facts="1", why=" ")
    assert "Left off the pages: 1. 0 still" in call(game, "writer", "leave_facts_off", facts="1", why="It counts down.")
    assert fact(game, 1)["aside"] == "It counts down." and "Nothing left" in call(game, "writer", "facts_to_write")
    doc_facts.decide(game, "game", 1, "write")
    assert docs_writer.left(game, "game") == 1 and fact(game, 1)["aside"] == ""


def test_what_was_written_up_travels_with_the_save(game, tmp_path):  # noqa: F811
    keep(game, "Laps count up.", "Tyres wear with speed.")
    call(game, "writer", "write_doc", title="Laps", text="[[func_0]] counts.", facts="1")
    call(game, "writer", "leave_facts_off", facts="2", why="Too odd.")
    other = home(tmp_path / "two")
    docs_saves.restore(other, "game", game.save_folder, lambda _: None)
    assert sorted((f["written"], f["page"], f["aside"]) for f in doc_facts.listing(other, "game")) == [
        (False, "", "Too odd."), (True, "laps", "")]
    index = game.save_folder / docs_saves.INDEX  # a save from before the writer says neither
    saved = json.loads(index.read_text())
    for entry in saved["facts"].values():
        del entry["written"], entry["aside"]
    index.write_text(json.dumps(saved))
    third = home(tmp_path / "three")
    docs_saves.restore(third, "game", game.save_folder, lambda _: None)
    assert docs_writer.left(third, "game") == 2


def test_facts_from_before_the_writer_can_be_written_up(game):  # noqa: F811
    keep(game, "Laps count up.")
    with game.project_store("game").tx() as db:
        db.execute("ALTER TABLE doc_facts DROP COLUMN written")
        db.execute("ALTER TABLE doc_facts DROP COLUMN aside")
    assert docs_writer.left(game, "game") == 1 and fact(game, 1)["written"] is False
    assert "Saved" in call(game, "writer", "write_doc", title="Laps", text="[[func_0]] counts.", facts=[1])
    assert docs_writer.left(game, "game") == 0


def test_the_writer_reads_code_and_writes_pages_only_and_there_is_one(game):  # noqa: F811
    keep(game, "Laps count up.")
    options = {"task": "docs"}
    assert docs_writer.configure(game, "game", options, 1) is options
    with pytest.raises(ValueError, match="one writer"):
        docs_writer.configure(game, "game", options, 2)
    agent = game.local_agent("writer")[0]
    session = SimpleNamespace(options=options, slug="game", state="working", label="Opus 1")
    docs_writer.bind(game, session, agent)
    with pytest.raises(ValueError, match="Opus 1 is already writing"):
        docs_writer.configure(game, "game", options, 1, [session])
    assert docs_writer.configure(game, "game", options, 1, [SimpleNamespace(**vars(session) | {"slug": "another"})])
    session.state = "stopped"
    assert docs_writer.configure(game, "game", options, 1, [session])
    names = set(tools.project_tools(game, "game", agent))
    assert docs_writer.REQUIRED <= names <= docs_writer.TOOLS and docs_writer.REQUIRED == tool_policy.connection_required(game, agent)
    assert "isn't one of its tools" in call(game, "writer", "compile_and_diff", function="func_0", source="int a;")
    matcher = game.local_agent("matcher")[0]
    game._agent_tool_tasks = {matcher.id: "matching"}
    assert not {"facts_to_write", "leave_facts_off", "write_doc"} & set(tools.project_tools(game, "game", matcher))


def test_a_started_writer_works_until_nothing_is_left_and_its_card_counts_the_facts(game, tmp_path, monkeypatch):  # noqa: F811
    """Through the real manager, with only the CLI process stubbed: it compiles nothing, which must not read as failing."""
    monkeypatch.setattr(agents.Manager, "_preflight_tools", lambda *a, **kw: None)
    monkeypatch.setattr(agents, "SESSION_GAP", 0)
    keep(game, "Laps count up.", "Tyres wear with speed.")
    manager = agents.Manager(game, tmp_path, "http://127.0.0.1:9/mcp")
    session = manager._record("game", "opencode", "writer", "writer", {"task": "docs", "per_session": 1})
    prompts = []

    def cli(s, token, workdir):
        prompts.append(manager.prompt(s))
        number = doc_facts.unwritten(game, "game")[0]["id"]
        name = f"func_{number - 1}"
        assert "Saved" in call(game, "writer", "write_doc", title=f"Page {number}", text=f"[[{name}]] does.", facts=str(number))
        return True
    monkeypatch.setattr(manager, "_run_cli", cli)
    manager._run(session)
    assert len(prompts) == 2 and "facts_to_write()" in prompts[0] and "Do up to 1 batches" in prompts[0]
    assert session.state not in ("paused", *agents.LIVE) and "nothing left to write up" in session.why
    row = agent_metrics.results(game, "game", [SimpleNamespace(agent_name="writer", options={})])["writer"]
    assert row["polished"] == 2 and row["last_polish"] is not None


def marked(net, open_to_agents=True):
    """A page on func_0 and func_1, whose code in func_0 changed since."""
    written_docs.save(net, "game", "Laps", "[[func_0]] counts, [[func_1]] draws.", open_to_agents=open_to_agents)
    put(net, "func_0", target=b"\1" * 16)


def changed(net):
    return written_docs.read(net, "game", "laps")["changed"]


def test_the_writer_clears_a_mark_only_by_saying_what_the_code_does_now(game):  # noqa: F811
    marked(game)
    assert docs_writer.left(game, "game") == 1 and docs_writer.configure(game, "game", {"task": "docs"}, 1)
    assert "laps: Laps: func_0's code changed" in call(game, "writer", "pages_to_check")
    assert "1 marked pages are left" in call(game, "writer", "facts_to_write")
    assert "say in why what the changed code does now: [[func_0]]" in call(game, "writer", "page_checked", page="laps", why="Looks fine.")
    assert changed(game)
    assert "isn't marked any more. 0 marked" in call(game, "writer", "page_checked", page="laps", why="[[func_0]] still counts, by two.")
    assert not changed(game) and docs_writer.left(game, "game") == 0
    rename(game, "func_0", "AddLap")
    found = written_docs.read(game, "game", "laps")
    assert (found["checked"]["by"], found["checked"]["why"]) == ("writer", "[[AddLap]] still counts, by two.")
    assert found["written_at"] < found["checked"]["at"] == found["updated_at"]
    assert found["cites"]["AddLap"] == {"kind": "function"} and found["revision"] == 1
    assert "nothing to check" in call(game, "writer", "page_checked", page="laps", why="Again.")


def test_an_agent_that_adds_to_a_marked_page_leaves_it_marked(game):  # noqa: F811
    """Any save used to take today's code as read: a fact added at the end cleared the mark nobody had looked at."""
    marked(game)
    said = call(game, "writer", "write_doc", title="Laps", text="[[func_0]] counts, [[func_1]] draws, [[func_2]] ends.", page="laps", revision=1)
    assert "still marked for another look: func_0" in said and changed(game) == ["func_0's code changed"]
    put(game, "func_2", target=b"\2" * 16)
    assert changed(game) == ["func_0's code changed", "func_2's code changed"]
    call(game, "writer", "page_checked", page="laps", why="[[func_0]] counts by two; [[func_2]] ends the race.")
    said = call(game, "writer", "write_doc", title="Laps", text="[[func_1]] draws.", page="laps", revision=2)
    assert "still marked" not in said and not changed(game) and written_docs.read(game, "game", "laps")["checked"] == {}


def test_a_page_on_code_that_is_gone_is_written_anew_not_just_checked(game):  # noqa: F811
    marked(game)
    put(game, "func_0", meta=json.dumps({"gone": True}))
    assert "func_0, which is gone" in call(game, "writer", "page_checked", page="laps", why="[[func_0]] is gone.")
    call(game, "writer", "write_doc", title="Laps", text="[[func_1]] draws.", page="laps", revision=1)
    assert not changed(game) and docs_writer.left(game, "game") == 0


def test_pages_only_the_user_changes_wait_for_the_user(game):  # noqa: F811
    marked(game, open_to_agents=False)
    assert docs_writer.left(game, "game") == 0 and "No page is marked" in call(game, "writer", "pages_to_check")
    assert "only they check it" in call(game, "writer", "page_checked", page="laps", why="[[func_0]] counts.")
    assert written_docs.checked(game, "game", "laps")["checked"]["by"] == "" and not changed(game)


def test_a_check_travels_with_the_save(game, tmp_path):  # noqa: F811
    """The text is the same, so the newer save was taken for nothing new and the other computer's page stayed marked."""
    marked(game)
    other = home(tmp_path / "two")
    put(other, "func_0", target=b"\1" * 16)
    docs_saves.restore(other, "game", game.save_folder, lambda _: None)
    assert changed(other)
    call(game, "writer", "page_checked", page="laps", why="[[func_0]] counts by two.")
    docs_saves.restore(other, "game", game.save_folder, lambda _: None)
    assert not changed(other) and written_docs.read(other, "game", "laps")["checked"]["why"] == "[[func_0]] counts by two."
    third = home(tmp_path / "three")
    docs_saves.restore(third, "game", game.save_folder, lambda _: None)
    assert written_docs.read(third, "game", "laps")["checked"]["by"] == "writer"
    index = game.save_folder / docs_saves.INDEX
    saved = json.loads(index.read_text())
    saved["pages"]["laps"]["checked"] = "yes"
    index.write_text(json.dumps(saved))
    with pytest.raises(NetworkError, match="Fix docs.json"):
        docs_saves.publish(game, "game")


def test_pages_from_before_checks_were_kept_can_be_checked(game):  # noqa: F811
    marked(game)
    with game.project_store("game").tx() as db:
        db.execute("ALTER TABLE doc_pages DROP COLUMN checked")
    assert written_docs.read(game, "game", "laps")["checked"] == {} and changed(game)
    call(game, "writer", "page_checked", page="laps", why="[[func_0]] counts by two.")
    assert not changed(game)
