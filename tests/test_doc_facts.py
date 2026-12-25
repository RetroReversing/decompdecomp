"""Facts agents propose for the Docs tab: what they rest on is checked, the user decides, and a fact or page whose code
changed is flagged until somebody looks again."""
import json

import pytest

from decompnet.app import doc_facts, docs_saves, docs_view, tools, written_docs
from decompnet.network import NetworkError
from tests.test_written_docs import call, game, home, rename  # noqa: F401 (game is a fixture)

FACT = dict(text="The lap timer counts in hundredths.", basis="assembly", evidence="[[func_0]] divides by 100.")


def put(net, name, **values):
    with net.project_store("game").tx() as db:
        db.execute(f"UPDATE functions SET {','.join(k + '=?' for k in values)} WHERE name=?", (*values.values(), name))


def facts(net):
    return doc_facts.listing(net, "game")


def brief(net, name):
    fn = net.project_store("game").one("SELECT * FROM functions WHERE name=?", name)
    return "\n".join(written_docs.brief(net, net.project_row("game"), fn))


def test_matched_c_is_checked_and_every_fact_cites_code(game):  # noqa: F811
    assert "isn't matched" in call(game, "opus", "propose_doc", **FACT | {"basis": "matched"})
    assert "no basis" in call(game, "opus", "propose_doc", **FACT | {"basis": "certain"})
    assert "cite the functions" in call(game, "opus", "propose_doc", **FACT | {"evidence": "I read it"})
    assert "func_99" in call(game, "opus", "propose_doc", **FACT | {"evidence": "[[func_99]]"})
    assert "say in evidence" in call(game, "opus", "propose_doc", **FACT | {"evidence": ""})
    assert "no written page" in call(game, "opus", "propose_doc", **FACT, page="nope")
    assert not doc_facts._ready(game.project_store("game"))  # nothing refused was kept, nor a table made for it
    put(game, "func_0", status="matched")
    with game.project_store("game").tx() as db:  # a real project's rows start in the billions; its facts still count from 1
        for sql in doc_facts.SCHEMA:
            db.execute(sql)
        db.execute("INSERT INTO doc_facts VALUES(60129542145,'x',0,?,'x','guess','','','dismissed','',0,0,0,'')",
                   (game.project_row("game")["id"],))
    assert "Proposed as fact 1 (matched c)" in call(game, "opus", "propose_doc", **FACT | {"basis": "matched"})


def test_a_proposal_reaches_briefs_only_once_the_user_keeps_it(game):  # noqa: F811
    call(game, "opus", "propose_doc", **FACT)
    assert docs_view.listing(game, "game")["facts_waiting"] == 1 and "hundredths" not in brief(game, "func_0")
    assert "(assembly, not reviewed)" in call(game, "gpt", "search_docs", query="lap hundredths")
    assert docs_view.documented_in(game, "game", "func_0")["pages"][0]["page"] == "facts"
    doc_facts.decide(game, "game", 1, "keep")
    assert "counts in hundredths. (assembly)" in brief(game, "func_0") and "hundredths" not in brief(game, "func_1")
    doc_facts.decide(game, "game", 1, "dismiss")
    assert facts(game) == [] and brief(game, "func_0") == ""
    assert "dismissed" in call(game, "gpt", "propose_doc", **FACT)


def test_the_same_fact_again_raises_its_basis_and_never_lowers_it(game):  # noqa: F811
    call(game, "opus", "propose_doc", **FACT)
    assert "propose_doc(fact=1" in call(game, "gpt", "propose_doc", **FACT)
    again = dict(fact=1, evidence="[[func_0]] matched.")
    assert "nothing to add" in call(game, "gpt", "propose_doc", **again, basis="guess")
    put(game, "func_0", status="matched")
    assert "now rests on matched c" in call(game, "gpt", "propose_doc", **again, basis="matched")
    assert (facts(game)[0]["basis"], facts(game)[0]["text"]) == ("matched", FACT["text"])


def test_only_changed_code_flags_a_fact_and_a_page(game):  # noqa: F811
    put(game, "func_0", status="matched", matched_source="int a;")
    call(game, "opus", "propose_doc", **FACT | {"basis": "matched"})
    doc_facts.decide(game, "game", 1, "keep")
    written_docs.save(game, "game", "Timer", "[[func_0]] counts.")
    flagged = lambda: (facts(game)[0]["changed"], written_docs.read(game, "game", "timer")["changed"])  # noqa: E731
    rename(game, "func_0", "AddLap")
    put(game, "AddLap", matched_source="int better;")
    assert flagged() == ([], []) and "[[AddLap]] divides" in facts(game)[0]["evidence"]
    put(game, "AddLap", status="open")
    assert flagged()[0] == flagged()[1] == ["AddLap isn't matched any more"]
    assert doc_facts.decide(game, "game", 1, "checked")["facts"][0]["basis"] == "assembly"  # "matched" would be untrue
    put(game, "AddLap", status="matched", target=b"\1" * 16)
    assert flagged()[0] == ["AddLap's code changed"] and docs_view.listing(game, "game")["written"][0]["changed"]
    assert "hundredths" not in brief(game, "AddLap")
    assert "needs another look: AddLap's code changed" in call(game, "gpt", "docs", page="facts")
    assert "Needs another look" in call(game, "gpt", "docs", page="timer")
    doc_facts.decide(game, "game", 1, "checked")
    written_docs.checked(game, "game", "timer")
    assert flagged() == ([], [])
    put(game, "AddLap", meta=json.dumps({"gone": True}))
    assert flagged()[0] == ["AddLap is gone"]
    assert written_docs.checked(game, "game", "timer")["changed"] == []


def test_an_agent_can_check_a_flagged_fact_with_the_same_basis(game):  # noqa: F811
    call(game, "opus", "propose_doc", **FACT)
    put(game, "func_0", target=b"\1" * 16)
    assert "checked against today" in call(game, "gpt", "propose_doc", fact=1, basis="assembly", evidence="[[func_0]] still does.")
    assert facts(game)[0]["changed"] == [] and facts(game)[0]["author"] == "gpt"


def test_a_public_decomps_code_is_its_instructions_not_its_names():
    row = lambda asm: {"target": None, "asm": asm}  # noqa: E731
    was = written_docs.stamp(row("glabel func_1\n/* 80000000 27BDFFE8 */ addiu $sp, $sp, -0x18\n.L1:\n  jal func_2\n"))
    assert was and was == written_docs.stamp(row("glabel Boot\n/* 80000010 27BDFFE8 */ addiu $sp, $sp, -0x18\n.L9:\n  jal Setup\n"))
    assert was != written_docs.stamp(row("glabel Boot\n addiu $sp, $sp, -0x18\n j Setup\n"))


def test_facts_show_under_their_page_and_travel_with_the_save(game, tmp_path):  # noqa: F811
    written_docs.save(game, "game", "Timer", "[[func_0]] counts.")
    call(game, "opus", "propose_doc", **FACT, page="timer")
    assert [f["id"] for f in written_docs.read(game, "game", "timer")["facts"]] == [1]
    other = home(tmp_path / "two")
    with other.project_store("game").tx() as db:
        db.execute("UPDATE functions SET target=? WHERE name='func_0'", (b"\2" * 16,))
    assert docs_saves.restore(other, "game", game.save_folder, lambda _: None) == 2
    [fact] = facts(other)
    assert (fact["author"], fact["status"], fact["page"], fact["changed"]) == ("opus", "proposed", "timer", ["func_0's code changed"])
    doc_facts.decide(game, "game", 1, "dismiss")
    docs_saves.restore(other, "game", game.save_folder, lambda _: None)
    assert facts(other) == []
    index = game.save_folder / docs_saves.INDEX
    saved = json.loads(index.read_text())
    next(iter(saved["facts"].values()))["basis"] = "made up"
    index.write_text(json.dumps(saved))
    with pytest.raises(NetworkError, match="Fix docs.json"):
        docs_saves.publish(game, "game")


def test_facts_alone_are_saved_and_a_page_from_before_them_still_works(game):  # noqa: F811
    store = game.project_store("game")
    with store.tx() as db:
        for sql in written_docs.SCHEMA:
            db.execute(sql.replace(", code TEXT, matched INTEGER", ""))
        db.execute("INSERT INTO doc_pages(id,project_id,slug,title,topic,body,revision,created_at,updated_at) "
                   "VALUES(1,?,'old','Old','other','[[func_0]]',1,1,1)", (game.project_row("game")["id"],))
        db.execute("INSERT INTO doc_cites SELECT 1,name,id,vram FROM functions WHERE name='func_0'")
    assert written_docs.read(game, "game", "old")["changed"] == []
    written_docs.checked(game, "game", "old")
    put(game, "func_0", target=b"\1" * 16)
    assert written_docs.read(game, "game", "old")["changed"] == ["func_0's code changed"]
    written_docs.delete(game, "game", "old")
    call(game, "opus", "propose_doc", **FACT)
    assert "facts" in json.loads((game.save_folder / docs_saves.INDEX).read_text())
    with pytest.raises(NetworkError, match="Choose another title"):
        written_docs.save(game, "game", "Types", "text")  # docs(page="types") would never reach it


def test_matching_helpers_are_offered_it_and_told_when(game):  # noqa: F811
    who = game.local_agent("m")[0]
    game._agent_tool_tasks = {who.id: "matching"}
    assert "propose_doc" in tools.project_tools(game, "game", who)
    assert "propose_doc" in tools.WORK_PROMPT and "propose_doc" in tools.FORK_PROMPT
