"""Mod specs (docs/MODDING.md, "Specs"): a mod's spec kept with it, the common specs each console offers, and the
helpers that write a mod from its spec (app/mod_agents.py)."""

import zipfile
from pathlib import Path

import pytest

from decompnet.app import mod_agents, tool_policy, tools
from decompnet.app import mods as app_mods
from decompnet.consoles import CONSOLES, get
from decompnet.mods import common_specs, store
from decompnet.mods import manifest as manifests
from decompnet.network import NetworkError
from tests.test_mods import NRM_HEADER, project

SPEC = "## Goal\n\nThe game is faster.\n\n## Done when\n\nspeed_get returns 10.\n"
GOOD = '#include "modding.h"\n\n/* the spec asks for 10 */\nRECOMP_PATCH s32 speed_get(void) {\n    return 10;\n}\n'
SUMMARY = "Replaces speed_get so it returns 10 instead of 3. Untested in play; nothing in the spec is left undone."


def test_a_spec_is_kept_with_its_mod_and_waits_until_the_mod_is_written_from_it(tmp_path):
    root = tmp_path / "mods"
    store.create(root, manifests.Manifest(id="fast"), "", SPEC)
    record = store.read(root, "fast")
    assert record["spec"] == SPEC and record["written"] is None and store.spec_waiting(record)
    assert "/* ... */" in record["files"]["src"]["main.c"]  # no example hook: a helper writes its C
    store.record_spec(root, "fast", "written", "did it", "claude-1", 5.0)
    record = store.read(root, "fast")
    assert not store.spec_waiting(record) and record["written"] == {
        "spec": SPEC, "state": "written", "summary": "did it", "by": "claude-1", "at": 5.0, "again": False}
    store.write_spec(root, "fast", SPEC + "\nAnd louder.\n")  # changing the spec is how a mod is modified
    assert store.spec_waiting(store.read(root, "fast"))
    store.write_spec(root, "fast", SPEC + "  \n")  # (white space at its ends is no change)
    assert not store.spec_waiting(store.read(root, "fast"))
    store.record_spec(root, "fast", None)  # "try again": the same spec waits once more
    assert store.spec_waiting(store.read(root, "fast"))
    with pytest.raises(NetworkError, match="at most 32 KB"):
        store.write_spec(root, "fast", "x" * 40_000)
    with pytest.raises(NetworkError, match="written or given up on"):
        store.record_spec(root, "fast", "half")
    # a mod with no spec is the user's own C and never waits; an emptied spec is no spec
    store.write_spec(root, "fast", "  \n")
    assert not (root / "fast" / "spec.md").exists() and not store.spec_waiting(store.read(root, "fast"))
    # the spec, and which spec the C was written from, travel in the shared zip
    store.write_spec(root, "fast", SPEC)
    store.record_spec(root, "fast", "gave_up", "no C for it", "claude-1", 6.0)
    packed = store.pack(root, "fast")
    assert {"fast/spec.md", "fast/spec.json"} <= set(zipfile.ZipFile(__import__("io").BytesIO(packed)).namelist())
    assert store.unpack(tmp_path / "theirs", packed) == "fast"
    theirs = store.read(tmp_path / "theirs", "fast")
    assert theirs["spec"] == SPEC and theirs["written"]["state"] == "gave_up" and not store.spec_waiting(theirs)
    (tmp_path / "theirs" / "fast" / "spec.json").write_text('{"spec": 3, "state": "written"}')  # one broken by hand
    assert store.read(tmp_path / "theirs", "fast")["written"] is None


def test_every_console_offers_the_common_specs_with_what_it_knows_and_without_what_it_cant_use():
    shared = common_specs.load(common_specs.SHARED)
    assert {"sixty_fps", "widescreen", "skip_intro"} <= set(shared)
    for folder in [common_specs.SHARED, *Path(common_specs.__file__).parents[1].glob("consoles/*/mod_specs")]:
        for path in folder.glob("*.md"):  # every file is a spec: a title, a summary, the rule, and its text or none
            spec = common_specs.parse(path.stem, path.read_text(encoding="utf-8"))
            assert spec is not None and spec.title and spec.summary, path
            assert path.stem in shared or spec.text, path  # a console's "not offered" is of a shared spec
            assert manifests.ID.fullmatch(f"game_{spec.id}"), path  # a mod made from it is named after it
    for console in CONSOLES:
        offered = {spec.id: spec for spec in common_specs.for_console(console)}
        assert {"sixty_fps", "skip_intro"} <= set(offered), console.id
        assert all("## Done when" in spec.text for spec in offered.values()), console.id
    n64 = {spec.id: spec for spec in common_specs.for_console(get("n64"))}
    assert "## On the Nintendo 64" in n64["widescreen"].text and "guPerspective" in n64["widescreen"].text
    assert n64["widescreen"].text.startswith(shared["widescreen"].text)  # the shared spec, then the console's part
    assert "osViSwapBuffer" in n64["sixty_fps"].text and "VIWaitForRetrace" not in n64["sixty_fps"].text
    assert "VIWaitForRetrace" in {s.id: s for s in common_specs.for_console(get("gc"))}["sixty_fps"].text
    for handheld in ("gba", "nds", "psp"):  # one screen, one shape: the reason is kept for the tab to say
        assert "widescreen" not in {s.id for s in common_specs.for_console(get(handheld))}
        assert common_specs.not_offered(get(handheld))[0].summary.startswith("Not offered:")
    assert common_specs.not_offered(get("n64")) == []


def test_a_project_keeps_specs_of_its_own_and_one_named_as_a_common_spec_takes_its_place(tmp_path):
    net, root = project(tmp_path)
    mods_root, console = root / "mods", get("n64")
    assert common_specs.project(mods_root) == {} and all(not s["own"] for s in app_mods.status(net, "game")["specs"])
    kept = app_mods.keep_spec(net, "game", {"title": "  Faster   text ", "summary": "Dialogue prints\nat once.", "text": SPEC})
    assert kept == {"spec": "faster_text", "title": "Faster text", "replaced": False}
    assert (mods_root / "_specs" / "faster_text.md").read_text().startswith("# Faster text\n\nDialogue prints at once.\n\n---\n")
    offered = app_mods.status(net, "game")["specs"]
    assert offered[0] == {"id": "faster_text", "title": "Faster text", "summary": "Dialogue prints at once.",
                          "text": SPEC.strip(), "own": True, "common": False}
    assert [s["id"] for s in offered[1:]] == [s.id for s in common_specs.for_console(console)]
    assert store.ids(mods_root) == []  # the folder of specs is no mod (no mod's id starts with "_")
    # kept again under the same name: improved, not listed twice
    better = app_mods.keep_spec(net, "game", {"title": "faster TEXT", "summary": "", "text": SPEC + "\nAnd menus too."})
    assert better["replaced"] and [s["id"] for s in app_mods.status(net, "game")["specs"] if s["own"]] == ["faster_text"]
    assert "And menus too." in app_mods.status(net, "game")["specs"][0]["text"]
    # one named as a common spec takes its place in this project, and removing it brings the common one back
    common = {s.id: s for s in common_specs.for_console(console)}["widescreen"]
    assert common_specs.spec_id(common.title) == "widescreen_16_9" and common_specs.spec_id("Widescreen") == "widescreen"
    app_mods.keep_spec(net, "game", {"title": "Widescreen", "summary": "This game's.", "text": "Patch func_80000430."})
    wide = [s for s in app_mods.status(net, "game")["specs"] if s["id"] == "widescreen"]
    assert wide == [{"id": "widescreen", "title": "Widescreen", "summary": "This game's.", "text": "Patch func_80000430.",
                     "own": True, "common": True}]
    assert app_mods.forget_spec(net, "game", {"spec": "widescreen"}) == {"spec": "widescreen"}
    back = [s for s in app_mods.status(net, "game")["specs"] if s["id"] == "widescreen"]
    assert back[0]["text"] == common.text and not back[0]["own"]
    # a mod made from a kept spec has its own copy: removing the kept one changes no mod
    app_mods.create(net, "game", {"id": "fast", "spec": app_mods.status(net, "game")["specs"][0]["text"]})
    app_mods.forget_spec(net, "game", {"spec": "faster_text"})
    assert "And menus too." in store.read(mods_root, "fast")["spec"] and common_specs.project(mods_root) == {}
    assert common_specs.spec_id("60 fps") == "spec_60_fps" and len(common_specs.spec_id("x" * 90)) == 41
    for data, why in [({"title": "", "text": SPEC}, "Give the spec a name"), ({"title": "ワイド", "text": SPEC}, "letters or digits"),
                      ({"title": "Wide", "text": "  "}, "no spec to save yet"), ({"title": "Wide", "text": "x" * 40_000}, "at most 32 KB"),
                      ({"title": "Wide", "text": 3}, "kept with its name")]:
        with pytest.raises(NetworkError, match=why):
            app_mods.keep_spec(net, "game", data)
    for missing in ("faster_text", "../fast/spec", ""):
        with pytest.raises(NetworkError, match="keeps no spec of that name"):
            app_mods.forget_spec(net, "game", {"spec": missing})
    (mods_root / "_specs" / "broken.md").write_text("no title or rule")  # one broken by hand isn't offered
    assert "broken" not in {s["id"] for s in app_mods.status(net, "game")["specs"]}


def helper(net, name="claude-fable-5.2"):
    return net.local_agent(name)[0]


class Session:
    options = {"task": "mods"}
    slug = "game"


def test_a_helper_writes_a_mod_from_its_spec_and_the_spec_waits_again_only_when_it_changes(tmp_path, monkeypatch):
    net, root = project(tmp_path)
    monkeypatch.setattr(app_mods, "compiles", lambda net, proj, mod_id: None)  # (no compiler here: its own test)
    with pytest.raises(ValueError, match="No mod has a spec waiting"):
        mod_agents.configure(net, "game", {"task": "mods"}, 1)
    assert mod_agents.configure(net, "game", {"task": ""}, 1) == {"task": ""}
    made = app_mods.create(net, "game", {"id": "fast", "spec": SPEC})
    app_mods.create(net, "game", {"id": "by_hand"})
    assert made == {"id": "fast", "spec_waiting": True}
    listed = {m["id"]: m["spec"] for m in app_mods.status(net, "game")["mods"]}
    assert listed["fast"]["waiting"] and listed["fast"]["has"] and not listed["by_hand"]["has"]
    assert mod_agents.left(net, "game") == 1 and mod_agents.configure(net, "game", {"task": "mods"}, 1)
    first, second = helper(net), helper(net, "claude-opus-5.6-2")
    for agent in (first, second):
        mod_agents.bind(net, Session(), agent)
    with pytest.raises(NetworkError, match="Claim this mod first"):
        mod_agents.guard(net, first, "game", "write_mod_file", {"mod": "fast"})
    with pytest.raises(NetworkError, match="isn't one of their tools"):
        mod_agents.guard(net, first, "game", "compile_and_diff", {})
    brief = mod_agents.claim(net, first, "game")
    assert brief.startswith("Claimed fast (1 spec waiting).") and f"<spec>\n{SPEC.strip()}\n</spec>" in brief
    assert "src/main.c:" in brief and "the mod does nothing yet" in brief
    assert app_mods.status(net, "game")["writing"] == ["fast"]
    assert mod_agents.claim(net, second, "game").startswith("Nothing is left to claim")
    assert mod_agents.claim(net, second, "game", "fast") == "Another helper holds that mod."
    with pytest.raises(NetworkError, match="no spec waiting"):
        mod_agents.claim(net, second, "game", "by_hand")
    with pytest.raises(NetworkError, match="Claim this mod first"):
        mod_agents.guard(net, second, "game", "finish_mod", {"mod": "fast"})
    mod_agents.guard(net, first, "game", "write_mod_file", {"mod": "fast"})

    # every write answers with the tab's checks; a mod that fails one, or changes nothing, can't be finished
    wrong = mod_agents.write(net, first, "game", "fast", "main.c", 'RECOMP_HOOK("func_80000430") void early(void) {}')
    assert wrong.startswith("Wrote fast/src/main.c.") and "1 problem" in wrong and "match it first" in wrong
    refused = mod_agents.finish(net, first, "game", "fast", SUMMARY)
    assert refused.startswith("Not finished") and store.spec_waiting(store.read(root / "mods", "fast"))
    with pytest.raises(NetworkError, match="needs a summary for the user"):
        mod_agents.finish(net, first, "game", "fast", "done")
    right = mod_agents.write(net, first, "game", "fast", "main.c", GOOD)
    assert "Checks pass: 1 change to the game (patch speed_get)" in right and "only the checks above were run" in right
    assert "notes.h" in mod_agents.write(net, first, "game", "fast", "notes.h", "/* nothing */")
    assert (root / "mods" / "fast" / "include" / "notes.h").is_file()
    assert "Deleted fast/include/notes.h" in mod_agents.delete(net, first, "game", "fast", "notes.h")
    assert "```c\n#include \"modding.h\"" in mod_agents.get(net, "game", "fast", "main.c")
    assert mod_agents.finish(net, first, "game", "fast", SUMMARY).startswith("fast is written from its spec")
    record = store.read(root / "mods", "fast")
    assert record["written"]["state"] == "written" and record["written"]["by"] == first.name
    assert record["files"]["src"]["main.c"] == GOOD and mod_agents.left(net, "game") == 0
    now = {m["id"]: m for m in app_mods.status(net, "game")["mods"]}["fast"]
    assert now["spec"]["state"] == "written" and now["spec"]["summary"] == SUMMARY and now["problems"] == []
    assert app_mods.status(net, "game")["writing"] == []
    assert mod_agents.claim(net, first, "game").startswith("Nothing is left to claim")
    events = [r["kind"] for r in net.project_store("game").all("SELECT kind FROM events WHERE agent_id=?", first.id)]
    assert events.count("mod_write") == 3 and events[-1] == "mod_written"  # (the session got somewhere)

    # the user changes the spec: the mod waits again, and the next helper is told what changed and what was done
    app_mods.save(net, "game", {"id": "fast", "spec": SPEC.replace("returns 10", "returns 12")})
    again = mod_agents.claim(net, second, "game")
    assert "It was written from an earlier spec by claude-fable-5.2" in again and SUMMARY in again
    assert "-speed_get returns 10." in again and "+speed_get returns 12." in again and "return 10;" in again
    with pytest.raises(NetworkError, match="needs a note for the user"):
        mod_agents.release(net, second, "game", "fast", "can't")
    note = "speed_get is read as a byte by its callers, so 12 would need them patched too; match func_80000430 first."
    assert mod_agents.release(net, second, "game", "fast", note).startswith("Released fast")
    gave_up = {m["id"]: m for m in app_mods.status(net, "game")["mods"]}["fast"]["spec"]
    assert gave_up["state"] == "gave_up" and gave_up["summary"] == note and mod_agents.left(net, "game") == 0
    app_mods.save(net, "game", {"id": "fast", "again": True})  # "Have a helper try again"
    retry = mod_agents.claim(net, first, "game")
    assert "given up on with this spec" in retry and "another try at the same spec" in retry and note in retry
    with pytest.raises(NetworkError, match="spec is text"):
        app_mods.save(net, "game", {"id": "fast", "spec": 3})


def test_a_write_is_compiled_where_this_computer_can_and_a_mod_that_doesnt_compile_isnt_finished(tmp_path, monkeypatch):
    from decompnet import toolchains

    net, _ = project(tmp_path)
    with net.store.tx() as db:
        db.execute("UPDATE context_versions SET header=?", (NRM_HEADER,))
    app_mods.create(net, "game", {"id": "fast", "spec": SPEC})
    recomp, me, built = get("n64").recomp_mods, helper(net), []
    monkeypatch.setattr(toolchains, "installed", lambda tool, *a, **k: {"path": "/tools"})
    monkeypatch.setattr(toolchains, "binary", lambda tool: Path("/tools") / tool)

    def build(manifest, sources, headers, **given):
        built.append(given["game_header"])
        if "missing_name" in sources["main.c"]:
            raise recomp.recomp.RecompError("Compiling src/main.c failed:\nsrc/main.c:6:12: error: use of undeclared identifier")
        return "fast.nrm", b"mod"

    monkeypatch.setattr(recomp, "build", build)
    mod_agents.claim(net, me, "game")
    broken = mod_agents.write(net, me, "game", "fast", "main.c", GOOD.replace("return 10;", "return missing_name;"))
    assert "It does not compile" in broken and "src/main.c:6:12: error" in broken and built[-1] == NRM_HEADER
    assert mod_agents.finish(net, me, "game", "fast", SUMMARY).startswith("Not finished")
    assert "It compiles for the recompiler's mod loader." in mod_agents.write(net, me, "game", "fast", "main.c", GOOD)
    assert mod_agents.finish(net, me, "game", "fast", SUMMARY).startswith("fast is written")
    monkeypatch.setattr(toolchains, "installed", lambda tool, *a, **k: None)  # nothing installed: never installs
    assert app_mods.compiles(net, app_mods._project(net, "game"), "fast") is None


def test_mod_helpers_get_their_tools_and_no_others_and_the_prompt_is_written(tmp_path, monkeypatch):
    from decompnet.agents import api as api_agent
    from decompnet.app import agent_metrics, agents

    net, _ = project(tmp_path)
    assert mod_agents.TASK in agents.NOT_MATCHING and mod_agents.REQUIRED <= mod_agents.TOOLS
    own = {"claim_mod", "get_mod", "write_mod_file", "write_mod_options", "delete_mod_file", "finish_mod", "release_mod"}
    assert own <= mod_agents.TOOLS and own <= set(tools.HANDLERS) and own <= tool_policy.OTHER_TASKS
    assert mod_agents.TOOLS <= set(tools.HANDLERS)  # every tool they are told of exists
    assert "mods" in tools.GUIDES and "RECOMP_PATCH" in tools.guide_text("mods")
    assert all(f'"{name}": (' in Path(api_agent.__file__).read_text() for name in own)  # the API helper's schemas
    assert "mod_written" in Path(agent_metrics.__file__).read_text()  # the card counts the mods a helper wrote
    me, other = helper(net), helper(net, "claude-opus-5.6-2")
    mod_agents.bind(net, Session(), me)
    names = list(tools.project_tools(net, "game", include_disabled=True))
    seen = tool_policy.visible(net, "game", names, me)
    assert own <= set(seen) and set(seen) <= mod_agents.TOOLS and "compile_and_diff" not in seen
    assert tool_policy.connection_required(net, me) == mod_agents.REQUIRED
    assert mod_agents.scope(net, other) is None and mod_agents.scope(net, None) is None
    # through the app's own dispatch, as a helper's call arrives: its tools answer, another task's is refused
    app_mods.create(net, "game", {"id": "fast", "spec": SPEC})
    monkeypatch.setattr(app_mods, "compiles", lambda net, proj, mod_id: None)
    assert tools._invoke(net, me, "game", "claim_mod", {}).startswith("Claimed fast")
    assert "Checks pass" in tools._invoke(net, me, "game", "write_mod_file", {"mod": "fast", "name": "main.c", "source": GOOD})
    with pytest.raises(NetworkError, match="isn't one of their tools"):
        tools._invoke(net, me, "game", "claim_function", {})
    assert tools._invoke(net, me, "game", "finish_mod", {"mod": "fast", "summary": SUMMARY}).startswith("fast is written")
    monkeypatch.setattr("decompnet.app.agent_startup.project_facts", lambda net, slug: {"title": "A homemade game"})
    text = mod_agents.prompt(net, Session())
    assert "A homemade game" in text and "Nintendo 64 games use the same API" in text and "{" not in text
    assert "claim_mod()" in text and "finish_mod(mod, summary)" in text and 'guide("mods")' in text
