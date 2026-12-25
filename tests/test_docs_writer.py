"""The writer (app/docs_writer.py): the helper that turns the facts the user kept into Docs pages."""
import json
from types import SimpleNamespace

import pytest

from decompnet.app import agent_metrics, agents, doc_facts, docs_saves, docs_writer, tool_policy, tools, written_docs
from tests.test_doc_facts import put
from tests.test_written_docs import call, game, home  # noqa: F401 (game is a fixture)


def keep(net, *texts):
    """Kept facts about func_0, func_1, ..., numbered from 1."""
    for index, text in enumerate(texts):
        assert "Proposed" in call(net, "opus", "propose_doc", text=text, basis="assembly", evidence=f"[[func_{index}]] shows it.")
        doc_facts.decide(net, "game", index + 1, "keep")


def fact(net, number):
    return next(f for f in doc_facts.listing(net, "game") if f["id"] == number)


def test_only_kept_facts_whose_code_is_the_same_wait_for_the_writer(game):  # noqa: F811
    with pytest.raises(ValueError, match="no kept facts"):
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
