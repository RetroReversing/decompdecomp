"""The Docs tab: pages made from what a project already recorded, and the way back from a function to them."""
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from decompnet import classes
from decompnet.app import docs_view, rom_explorer, view_cache
from decompnet.app.engine import RomNetwork
from decompnet.app.forkengine import ForkEngine
from decompnet.network import NetworkError
from tests.test_gui import GUI_TIMEOUT_SECONDS, NODE
from tests.test_loading import tiny_game

PROOF = {"name": "osWritebackDCache", "corpus": "libultra handwritten assembly", "variant": "libultra 2.0I", "verified": True}


@pytest.fixture
def game(tmp_path):
    net = RomNetwork(tmp_path / "docs.db", tmp_path)
    proj = tiny_game(net, functions=6)
    with net.project_store(proj["id"]).tx() as db:
        def put(name, **values):
            db.execute(f"UPDATE functions SET {','.join(k + '=?' for k in values)} WHERE name=?", (*values.values(), name))
        put("func_0", status="asm", meta=json.dumps({"verified_assembly": PROOF, "asm_code": "Verified SDK assembly"}))
        put("func_1", status="asm", meta=json.dumps({"asm_code": "uses coprocessor 0"}))
        put("func_2", status="matched", description="Adds the lap time to the total.", source_folder="race")
        put("func_3", description="Never mind me.", meta=json.dumps({"gone": True}))
        put("func_5", status="matched", description="Waits for a message.", description_source="sdk")
        put("func_4", status="asm", meta=json.dumps({"asm_code": "agents agreed", "not_c": {}}))
    yield net
    net.store.close_readers()
    net.store.conn.close()


def section(page, title):
    return next(s for s in page["sections"] if s["title"] == title)["rows"]


def test_sdk_code_and_the_games_own_assembly_are_on_different_pages(game):
    sdk, assembly = docs_view.build(game, "game", "sdk"), docs_view.build(game, "game", "assembly")
    assert [(r["name"], r["sdk"]) for r in section(sdk, "Library functions")] == [
        ("func_0", "osWritebackDCache"), ("func_5", "func_5")]
    assert section(sdk, "Libraries by their code")[0]["version"] == "libultra 2.0I"
    assert [r["evidence"] for r in section(sdk, "Library functions")] == ["Exact bytes", "Its name"]
    assert [(r["name"], r["by"]) for r in section(assembly, "Functions set aside")] == [
        ("func_1", "Its instructions or the project's files"), ("func_4", "Agents agreed")]


def test_descriptions_are_grouped_by_part_without_functions_that_left_the_build(game):
    page = docs_view.build(game, "game", "code")
    assert section(page, "Parts of the game") == [{"folder": "race", "functions": ["func_2"]}]
    assert section(page, "What the functions do")[0]["evidence"] == "Matched C"


def test_compilers_count_each_function_with_the_settings_it_is_built_with(game):
    proj = game._project("game")
    config = json.loads(proj["config"])
    config["compiler_ranges"] = [{"start": 0x100000, "end": 0x100020, "toolchain": "ee-gcc-2.96", "flags": ["-O1"]}]
    with game.store.tx() as db:
        db.execute("UPDATE projects SET config=? WHERE slug='game'", (json.dumps(config),))
    rows = section(docs_view.build(game, "game", "compilers"), "Compilers used")
    assert {r["flags"]: (len(r["functions"]), r["matched"]) for r in rows} == {"-O1": (2, 0), "-O2 -G8": (3, 2)}


def test_layout_puts_functions_in_their_segment_or_else_their_unit(game):
    assert len(section(docs_view.build(game, "game", "layout"), "Source units")[0]["functions"]) == 5
    proj = game._project("game")
    config = json.loads(proj["config"]) | {"segments": [
        {"name": "boot", "rom_start": 0, "rom_end": 0x20, "vram": 0x100000},
        {"name": "main", "rom_start": 0x20, "rom_end": 0x60, "vram": 0x100020}]}
    with game.store.tx() as db:
        db.execute("UPDATE projects SET config=? WHERE slug='game'", (json.dumps(config),))
    with game.project_store(proj["id"]).tx() as db:
        db.execute("UPDATE functions SET rom_offset=vram-0x100000")
    rows = section(docs_view.build(game, "game", "layout"), "Code segments")
    assert [(r["name"], r["functions"]) for r in rows] == [("boot", ["func_0", "func_1"]),
                                                         ("main", ["func_2", "func_4", "func_5"])]


def test_a_page_without_its_source_says_why(game, monkeypatch):
    monkeypatch.setattr(rom_explorer, "_source", lambda net, proj: {})
    page = docs_view.build(game, "game", "assets")
    assert "hasn't been scanned" in page["unavailable"] and page["tab"] == "rom" and not page["sections"]
    with pytest.raises(NetworkError, match="no Docs page"):
        docs_view.page(game, "game", "nonsense")


def scanned(monkeypatch):
    region = {"id": "0-10", "start": 0, "size": 16, "kind": "image", "references": [{"function": "func_2"}],
              "detected_asset": {"label": "CI4 16×104 texture", "kind": "image", "size": 16, "confidence": "tentative"}}
    monkeypatch.setattr(rom_explorer, "_source", lambda net, proj: {})
    monkeypatch.setattr(rom_explorer, "_read", lambda net, proj: {"report": {"regions": [region]}, "annotations": {}})


def test_assets_are_counted_by_format_with_the_functions_that_use_them(game, monkeypatch):
    scanned(monkeypatch)
    row = section(docs_view.build(game, "game", "assets"), "Recognised formats")[0]
    assert (row["format"], row["count"], row["users"]) == ("CI4 texture", 1, ["func_2"])


def test_a_function_leads_back_to_its_pages_even_after_a_restart(game, monkeypatch):
    def pages(name):
        return [p["page"] for p in docs_view.documented_in(game, "game", name)["pages"]]
    assert pages("func_0") == ["sdk"] and pages("func_1") == ["assembly"] and pages("func_2") == ["code"]
    assert pages("func_5") == ["sdk"] and pages("missing") == []
    scanned(monkeypatch)
    docs_view.build(game, "game", "assets")
    assert pages("func_2") == ["code", "assets"]
    del game._docs_listed  # the app started again: the saved page still knows
    monkeypatch.setattr(docs_view, "build", lambda *_: pytest.fail("the drawer must not build a page"))
    assert pages("func_2") == ["code", "assets"]


def test_the_last_built_page_opens_at_once(game):
    assert docs_view.page(game, "game", "sdk", cached=True) == {"cache_miss": True}
    fresh = docs_view.page(game, "game", "sdk")
    saved = docs_view.page(game, "game", "sdk", cached=True)
    assert saved["sections"] == json.loads(json.dumps(fresh["sections"]))
    assert view_cache.load(game, game._project("game"), "docs-sdk")


def test_every_page_builds_and_a_missing_game_file_is_said(game, tmp_path):
    assert "missing: /nowhere/game.rom" in docs_view.build(game, "game", "types")["unavailable"]
    (tmp_path / "game.rom").write_bytes(bytes(256))
    config = json.loads(game._project("game")["config"]) | {"segments": [
        {"name": "main", "rom_start": 0, "rom_end": 0x60, "vram": 0x100000}]}
    with game.store.tx() as db:
        db.execute("UPDATE projects SET root=?, config=? WHERE slug='game'", (str(tmp_path), json.dumps(config)))
    assert [s["title"] for s in docs_view.build(game, "game", "types")["sections"]] == ["C++ classes", "Struct layouts"]
    for page in docs_view.PAGES:
        if page != "assets":  # needs a game file
            built = docs_view.build(game, "game", page)
            assert built["sections"] or built["unavailable"], page
            for part in built["sections"]:
                keys = {c[0] for c in part["columns"]}
                assert part["sort"].lstrip("-") in keys
                assert all(keys <= row.keys() for row in part["rows"]), (page, part["title"])


def test_a_label_loses_only_what_tells_one_asset_from_the_next():
    said = {docs_view.ONE_OF_MANY.sub("", label) for label in (
        "CI8 16×104 texture", "libmus sample 12", "RGBA tile bank (4 images)", "F3DEX display-list mesh")}
    assert said == {"CI8 texture", "libmus sample", "RGBA tile bank", "F3DEX display-list mesh"}


def test_project_mode_reads_compilers_by_file_and_its_own_classes(game, monkeypatch):
    """PC, DS and GameCube projects: a compiler for each source file, and classes the console reads."""
    found = classes.Classes(by_vtable={0x500: classes.Class(0x500, 0, [0x100000, 0x999])}, names={0x500: "Player"},
                            labels={0x100000: "func_0", 0x999: "nobody"})
    rows = [{"name": "func_0", "status": "matched"}, {"name": "func_1", "status": "open"}]
    monkeypatch.setattr(game, "is_rom", lambda proj: False)
    monkeypatch.setattr(game, "filecompilers", SimpleNamespace(
        applies=lambda slug: True, _rows_by_file=lambda proj: {"src/a.cpp": rows},
        _files=lambda slug: [(0x1000, 0x1100, "src/a.cpp", "ee-gcc-2.96"), (0x1100, 0x1200, "src/b.cpp", "ee-gcc-2.96")]))
    monkeypatch.setattr(game, "forks", SimpleNamespace(
        get=lambda slug: (None, None, {}), _classes=lambda fp, cfg: found, _structs=lambda fp, cfg: None,
        _class_label=ForkEngine._class_label, _struct_label=ForkEngine._struct_label))
    used = section(docs_view.build(game, "game", "compilers"), "Compilers used")
    assert [(r["files"], r["matched"], r["functions"]) for r in used] == [(2, 1, ["func_0", "func_1"])]
    [player] = section(docs_view.build(game, "game", "types"), "C++ classes")
    assert (player["name"], player["virtuals"], player["functions"]) == ("Player", 2, ["func_0"])
    assert docs_view.documented_in(game, "game", "func_0")["pages"][-1]["what"] == "Player"


def test_the_tab_draws_sorts_and_escapes():
    if NODE is None:
        pytest.skip("needs node")
    subprocess.run([NODE, str(Path(__file__).with_name("gui_docs.js"))], check=True, capture_output=True, text=True,
                   timeout=GUI_TIMEOUT_SECONDS)
