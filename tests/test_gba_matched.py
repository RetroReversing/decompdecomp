"""A GBA game played with its own matched C, the ROM's code for the rest (consoles/gba/matched, app/matched_play.py): what
the C and its LLVM IR become, the switches and the report without any tool; and, where the tools are installed (CI has
none), a homemade game (projects/demo-gba-play) built and run beside the ROM alone."""
import array
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from elftools.elf.elffile import ELFFile
from starlette.testclient import TestClient

from decompnet import toolchains
from decompnet.app import matched_play, recompile, window
from decompnet.app.engine import RomNetwork
from decompnet.app.server import build as build_app
from decompnet.consoles.gba import emulator, matched, recomp
from decompnet.consoles.gba.matched import abi, headless, lower, pipeline, rom_code, source
from decompnet.forks import csource
from decompnet.network import NetworkError
from decompnet.port.readiness import readiness
from decompnet.port.wasm import calls as call_check
from decompnet.port.wasm import play as games
from decompnet.rom.symbols import Symbol, SymbolTable

DEMO = Path(__file__).parent.parent / "projects" / "demo-gba-play"
quiet = lambda *a: None  # noqa: E731


# ---- the C and its IR, with no tool ----

def test_the_c_keeps_agbccs_struct_sizes_and_loses_only_register_choices():
    text = ('struct A { u8 r; }; struct B { u8 x; } __attribute__((packed));\nunion { int a; char b; } u;\n'
            'void f(void) { register u32 x asm("r4"); asm("" : : : "r5", "memory"); asm("" : "=r" (x) : "0" (x)); g("struct {"); }')
    out = source.portable(text)
    assert "struct __attribute__((aligned(4))) A { u8 r; }" in out
    assert "struct B { u8 x; } __attribute__((packed))" in out, "a packed struct keeps its size"
    assert "union __attribute__((aligned(4))) {" in out
    assert "register u32 x ;" in out and '"r5"' not in out and '"memory"' in out
    assert '"=r" (x) : "0" (x)' in out and 'g("struct {")' in out
    assert source.refusal(text) is None
    assert source.refusal('void f(void) { asm("swi 5"); }') == "it has assembly instructions in its C"
    assert source.refusal('int y asm("r3"); void f(void) { asm(""); }') is None


IR = '''%struct.P = type { i16, i16 }
@g_seed = external global i32, align 4
@table = internal constant [2 x i16] [i16 1, i16 2], align 2

define i32 @game(i8 zeroext %0, ptr byval(%struct.P) align 4 %1) #0 {
  %3 = load i32, ptr @g_seed, align 4
  %4 = shl i32 %3, 4
  %5 = shl i32 %3, %4
  %6 = sdiv i32 %5, %4
  %7 = call signext i16 @other(i8 zeroext %0, i32 %6, i32 1, i32 2, i32 3) #1
  %8 = call i32 @other(i32 1)
  store i32 %6, ptr @table, align 4
  %9 = sext i16 %7 to i32
  ret i32 %9
}

declare signext i16 @other(i8 zeroext, i32, i32, i32, i32) #0
'''


def lowered(text=IR, **over):
    addresses = {"g_seed": 0x03001234, "other": 0x08000100, **over}
    work = lower.Function(text, "game", 0x08000200, (10, 40), addresses.get, lambda at: at >= 0x08000000, pipeline.Rom(
        b"\x00\x00\x01\x00\x01\x00\x02\x00").finder(b""))
    return work, work.lower()


def test_names_calls_and_arithmetic_become_the_consoles():
    work, out = lowered()
    assert f"load volatile i32, ptr inttoptr (i32 {0x03001234} to ptr)" in out
    assert "%4 = shl i32 %3, 4" in out and "@arm.shl(i32 %3, i32 %4)" in out, "only a shift the ARM does otherwise changes"
    assert "@arm.sdiv.i32(i32 %5, i32 %4)" in out
    assert out.count("call void @gba_w(") == 6 and f"call i64 @gba_call(i32 {0x08000101}, i32 5)" in out, "Thumb: bit 0"
    assert f"ptr inttoptr (i32 {0x08000004} to ptr)" in out, "a table of its own is the ROM's copy"
    assert "define void @gba_entry_08000200()" in out and "define internal i32 @game(" in out
    assert "@gba_tick(" in out
    assert [c["result"] for c in work.calls] == ["i16", "void"], "a result nobody reads isn't one"


@pytest.mark.parametrize("words, mode, value", [
    ([0x08000101], True, 0x08000101),  # the function's own word says the Thumb bit
    ([0x08000100], True, 0x08000100),  # ...or that the plain address was meant
    ([], True, 0x08000101),  # else the linker's rule
    ([0x08000101], "both", 0x08000101),
    ([], "both", 0x08000100),
    ([], False, 0x08000100),  # ARM
])
def test_a_function_the_c_calls_data_still_has_its_thumb_bit(words, mode, value):
    """`extern u8 f[];` naming a Thumb function: the matched build links its address with bit 0, so the C must too, or
    the ROM's code would later call it as ARM code."""
    code = b"".join(w.to_bytes(4, "little") for w in words)
    work = lower.Function("", "game", 0x08000200, (1, 1), {"f": 0x08000100}.get, lambda at: mode, None, code=code)
    assert work.number("f") == value


@pytest.mark.parametrize("change, over, why", [
    (("", ""), {"g_seed": None}, "doesn't say where g_seed is"),
    (("internal constant", "internal global"), {}, "keeps a variable of its own"),
    (("i16 1, i16 2", "i16 7, i16 2"), {}, "isn't in the ROM"),
    (("{ i16, i16 }", "{ i64, i16 }"), {}, "8-byte field"),  # (NeedsPacking: the build compiles it again, packed)
])
def test_what_cant_run_from_c_says_why(change, over, why):
    with pytest.raises(lower.Refused, match=why):
        lowered(IR.replace(*change), **over)


def test_an_assigned_to_cast_becomes_the_object_seen_as_that_type():
    text = "void f(u16 *p) {\n  *((u32 *)p)++ = 1;\n  (u8 *)(void *)p += 4;\n}\n"
    def said(line, start, stop):
        return (f"a.c:{line}:{start}:{{{line}:{start}-{line}:{stop}}}{{{line}:{stop}-{line}:{stop + 2}}}: error: "
                "assignment to cast is illegal, lvalue casts are not supported")
    out = source.lvalue_casts(text, said(2, 4, 14) + "\n" + said(3, 3, 18))
    assert "*(*((void)sizeof(char[" in out and "(__typeof__(u32 *) *)&(p)))++ = 1;" in out
    assert "(__typeof__(u8 *) *)&(p))) += 4;" in out and "sizeof(__typeof__(void *)) == sizeof(p)" in out
    assert "__builtin_classify_type(p) != 8" in out, "a float converts, it isn't its bytes"
    assert source.lvalue_casts(text, "a.c:2:4: error: something else") is None


LAYOUTS = """
*** Dumping AST Record Layout
         0 | struct Pair
         0 |   u16 lo
         2 |   u16 hi
           | [sizeof=4, align=4]

*** Dumping AST Record Layout
         0 | struct Bits
     0:0-6 |   u16 x
    0:7-15 |   u16 y
           | [sizeof=4, align=4]

*** Dumping AST Record Layout
         0 | struct Nest
         0 |   struct Pair pair
         0 |     u16 lo
         2 |     u16 hi
           | [sizeof=4, align=4]

*** Dumping AST Record Layout
         0 | union Bytes
         0 |   u32 word
         0 |   u8[4] b
           | [sizeof=4, align=4]

*** Dumping AST Record Layout
         0 | union Deep
         0 |   u32 word
         0 |   struct Pair pair
         0 |     u16 lo
         2 |     u16 hi
           | [sizeof=4, align=4]

*** Dumping AST Record Layout
         0 | Named
         0 |   float f
           | [sizeof=4, align=4]

*** Dumping AST Record Layout
         0 | union Real
         0 |   float f
         0 |   u32 word
           | [sizeof=4, align=4]
"""


@pytest.mark.parametrize("name, kind, register", [
    ("%struct.Pair", "thumb", False), ("%struct.Bits", "thumb", True), ("%struct.Nest", "thumb", True),
    ("%union.Bytes", "thumb", False), ("%union.Deep", "thumb", False), ("%struct.Named", "thumb", True),
    ("%union.Real", "thumb", True), ("%union.Real", "arm", False), ("%struct.Pair", "memory", False),
    ("%struct.Pair", None, None), ("%struct.Unknown", "thumb", None),
])
def test_agbccs_rule_for_a_struct_of_at_most_a_word(name, kind, register):
    assert abi.returned_in_register(name, 4, abi.records(LAYOUTS), kind) is register
    assert abi.returned_in_register(name, 12, {}, kind) is False


def test_only_a_compiler_whose_rule_is_known_has_one():
    assert abi.rule("agbcc", []) == "thumb" and abi.rule("agbcc_arm", []) == "arm"
    assert abi.rule("agbcc", ["-fpcc-struct-return"]) == "memory"
    assert abi.rule("camelot-gcc", []) is None


SRET = '''%struct.S = type { i16, i16 }

define void @game(ptr noalias sret(%struct.S) align 4 %0, i32 %1) #0 {
  %3 = alloca %struct.S, align 4
  call void @make(ptr sret(%struct.S) align 4 %3, i32 %1) #1
  ret void
}

declare void @make(ptr sret(%struct.S) align 4, i32) #0
'''


@pytest.mark.parametrize("fields, words, pointer", [(("u16 lo", "u16 hi"), 2, True), (("u16 lo",), 1, False)])
def test_a_small_struct_goes_where_agbcc_puts_it(fields, words, pointer):
    layout = "*** Dumping AST Record Layout\n  0 | struct S\n" + "".join(f"  0 |   {f}\n" for f in fields)
    work = lower.Function(SRET, "game", 0x08000200, (10, 40), {"make": 0x08000100}.get, lambda at: True, None,
                          records=lambda: abi.records(layout), convention="thumb")
    out = work.lower()
    assert f"call i64 @gba_call(i32 {0x08000101}, i32 {words})" in out, "through a pointer: it is the first word"
    entry = out.split("define void @gba_entry_08000200()")[1]
    assert entry.count("call i32 @gba_arg(") == words
    assert ("store volatile i8" in out.split("define void @gba_entry")[0]) is not pointer, "else r0 is stored"
    assert work.calls[0]["passed"] == (["ptr", "i32"] if pointer else ["i32"])


def test_a_static_is_where_the_matched_code_has_it():
    text = IR.replace("@table = internal constant", "@game.count = internal global").replace("@table", "@game.count")
    def with_places(placed):
        work = lower.Function(text, "game", 0x08000200, (10, 40), {"g_seed": 0x03001234, "other": 0x08000100}.get,
                              lambda at: at >= 0x08000000, None, placed=placed)
        return work.lower()
    assert f"ptr inttoptr (i32 {0x02000040} to ptr)" in with_places(lambda: {"names": {"count": 0x02000040}, "constants": []})
    with pytest.raises(lower.Refused, match=r"keeps a variable of its own \(count\).*nothing in the matched code"):
        with_places(lambda: {"names": {}, "constants": []})
    def unmatched():
        raise lower.Refused("its C no longer matches, so where its data is isn't shown")
    with pytest.raises(lower.Refused, match="no longer matches"):
        with_places(unmatched)


def test_calls_that_disagree_are_the_shared_checks_kinds():
    functions = [{"name": n, "vram": at} for n, at in (("a", 0x08000000), ("b", 0x08000100))]
    def call(passed, result, variadic=False):
        return {"address": 0x08000100, "callee": "b", "passed": passed, "result": result, "variadic": variadic}
    results = {"a": {"params": [], "returns": "void", "calls": [
        call(["i32", "ptr"], "void"), call(["i8", "i32"], "i32"), call(["i32"], "void", True)]},
        "b": {"params": ["i32", "i32"], "returns": "void", "calls": []}}
    found = pipeline.disagreements(functions, results)
    assert [r["kind"] for r in found["a"]] == ["void-result", "argument-type", "fixed-declared-variadic", "missing-arguments"]
    assert call_check.summary(found)["calls"] == 4


def test_a_button_script_is_the_players_masks():
    assert headless.keys("0:A, 10:right+b,20:") == "0:1,10:12,20:0"
    with pytest.raises(headless.HeadlessError, match="isn't a button press"):
        headless.keys("0:Z_TRIG")


def test_the_translation_doesnt_jump_past_the_c():
    text = """static uint32_t g_08000000(const RtApi* a, void* m, uint32_t entry) {
    switch (entry) {
    case 0u: goto L_08000100_t;
    }
    L_08000100_t:;
        c[15] = 0x08000200u;
        goto L_08000200_t;
        if (a->chain_gate(m)) return 0x08000100u;
        goto L_08000100_t;
    L_08000200_t:;
        goto L_08000200_a;
"""
    out = rom_code.patch(text, {0x08000201, 0x08000101})
    assert "return 0x08000201u;" in out and "goto L_08000200_t;" not in out
    assert "case 0u: goto L_08000100_t;" in out, "a group's own entry still gets there"
    assert "goto L_08000200_a;" in out, "ARM code at that address is another function"
    with pytest.raises(ValueError, match="doesn't know"):
        rom_code.patch("goto *table[n];", set())


def test_the_hardware_model_is_the_played_releases_source():
    assert toolchains.get("gba-core").source.startswith("JRickey/gba-recomp v0.4 ")
    assert toolchains.get("gba-recomp").source.startswith("JRickey/gba-recomp v0.4 "), "update both together"


# ---- the app's side ----

def demo_builder():
    spec = importlib.util.spec_from_file_location("demo_gba_play", DEMO / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_project(folder: Path, image: bytes, rows: list[dict], symbols: dict[str, int], header: str):
    net = RomNetwork(folder / "app.db", folder)
    root = folder / "game"
    root.mkdir()
    (root / "rom.gba").write_bytes(image)
    # the cartridge as the GBA's split lists it: one segment, which the judge reads constants from
    cfg = dict(kind="rom", platform="gba", rom=dict(file="rom.gba", sha1=hashlib.sha1(image).hexdigest()),
               segments=[dict(name="rom", rom_start=0, rom_end=len(image), vram=0x08000000)], compiler={"toolchain": "agbcc", "flags": list(toolchains.get("agbcc").flags)})
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,arch,big_endian,root,config) VALUES(?,?,?,?,?,?)",
                         ("game", "game", "arm", 0, str(root), json.dumps(cfg))).lastrowid
        db.execute("INSERT INTO context_versions(project_id,version,unit,header) VALUES(?,?,?,?)", (pid, 1, "", header))
        for r in rows:
            db.execute("INSERT INTO functions(project_id,name,size,n_insns,vram,rom_offset,status,meta,matched_source) "
                       "VALUES(?,?,?,?,?,?,?,?,?)", (pid, r["name"], r["size"], r["size"] // 2, r["vram"], r.get("rom", r["vram"] - 0x08000000),
                                                     "matched" if r["c"] else "open", json.dumps({"thumb": r["thumb"]}), r["c"]))
    functions = {r["name"] for r in rows}
    table = SymbolTable([Symbol(n, a, 0, "func" if n in functions else "data") for n, a in symbols.items()])
    net.symbols = lambda pid: table
    return net, root


def change_c(net, name: str, old: str, new: str) -> None:
    with net.store.tx() as db:
        [text] = db.execute("SELECT matched_source FROM functions WHERE name=?", (name,)).fetchone()
        assert old in text
        db.execute("UPDATE functions SET matched_source=? WHERE name=?", (text.replace(old, new), name))


@pytest.fixture
def small(tmp_path, monkeypatch):
    rows = [{"name": "one", "vram": 0x08000000, "size": 4, "thumb": True, "c": "int one(void) { return 1; }"},
            {"name": "two", "vram": 0x08000004, "size": 4, "thumb": True, "c": None}]
    net, root = make_project(tmp_path, bytes(64), rows, {}, "typedef int s32;")
    monkeypatch.setattr(recomp, "cache_folder", lambda: tmp_path / "cache")
    yield net, root
    games.stop("game")
    if hasattr(net, "autosave"):
        net.autosave.close()


def test_the_picker_offers_it_once_a_function_is_matched(small):
    net, root = small
    with net.progress.view():
        report = readiness(net, "game")
    first, second, _native = report["build_modes"]
    assert first["id"] == "recompiled" and second["id"] == "matched"
    assert second["runtimes"][0]["playable"] and second["runtimes"][0]["exportable"]
    assert report["matched_build"] is None and report["matched_build_available"] and report["calls_fixable"]
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='open', matched_source=NULL")
    assert [r["id"] for r in second["runtimes"]] == ["gba-matched", "gba-matched-translated"]
    assert not second["runtimes"][1]["exportable"], "the ROM's translated code never leaves the project"
    with net.progress.view():
        runtime, translated = readiness(net, "game")["build_modes"][1]["runtimes"]
    assert not translated["playable"]
    assert not runtime["playable"] and runtime["missing"] == ["a matched function"]
    with pytest.raises(NetworkError, match="No function is matched yet"):
        matched_play.build(net, "game", quiet)


def test_play_counts_what_runs_from_c_and_a_switch_needs_no_build(small, tmp_path, monkeypatch):
    if os.name == "nt":
        pytest.skip("the stand-in is a script")
    net, root = small
    program = tmp_path / "recomp"
    program.write_text(f"#!{sys.executable}\nimport os, pathlib, time\n"
                       "if pathlib.Path(__file__).with_name('says').exists(): print(\"decompdecomp: 1 functions run from the project's C\")\n"
                       "pathlib.Path('env').write_text(os.environ['DECOMP_GBA_ORIGINAL'])\n"
                       "pathlib.Path(os.environ['DECOMP_GBA_COUNTS']).write_text('08000001 7 one\\n')\n"
                       "print('STATUS playing', flush=True); time.sleep(60)\n")
    program.chmod(0o755)
    monkeypatch.setattr(toolchains, "ensure", lambda tid, log=print: tmp_path)
    monkeypatch.setattr(toolchains, "binary", lambda tid: program)

    def stand_in(functions, address, thumb, image, out, library, **how):
        assert [f["name"] for f in functions] == ["one"] and functions[0]["c"].startswith("typedef int s32;")
        library.write_bytes(b"library")
        return {"built": ["one"], "why": {}, "results": {"one": {"params": [], "returns": "i32", "calls": []}}}

    monkeypatch.setattr(matched, "_build", stand_in)
    with pytest.raises(NetworkError, match="started without your C"):
        matched_play.play(net, "game", quiet)
    assert games.running_result("game") is None, "that game is closed again"
    (tmp_path / "says").touch()
    result = matched_play.play(net, "game", quiet)
    assert result["native"] and "1 of the game's 2 functions run from your C" in result["message"]
    assert games.running_result("game") == {"url": None, "native": True}
    [place] = (tmp_path / "cache").glob("*-e.*")
    assert place.read_bytes() == b"library", "beside the ROM-only translation, never over it"
    assert games.stop("game")

    with net.progress.view():
        report = readiness(net, "game")
    assert report["matched_build"]["from_c"] == 1 and report["matched_build"]["reached"] == 1
    assert report["calls"]["calls"] == 0
    assert matched_play.set_original(net, "game", "one", True) == {"function": "one", "original": True}
    assert matched_play.listing(net, "game")["functions"] == [
        {"name": "one", "c": True, "original": True, "why": "", "calls": 7, "rom_calls": None}]
    matched_play.play(net, "game", quiet)
    assert (matched.folder(root) / "env").read_text() == "08000000"
    with pytest.raises(NetworkError, match="no function named"):
        matched_play.set_original(net, "game", "three", True)


def test_the_page_plays_the_chosen_build_and_switches_a_function(small, tmp_path, monkeypatch):
    net, root = small
    (tmp_path / ".decomp").mkdir()
    mcp, _, security, _ = build_app(net, tmp_path / ".decomp", 6497, "secret")
    monkeypatch.setattr(matched_play, "play", lambda net, slug, log, translated=False:
                        {"native": True, "message": f"played {slug}'s C" + (", translated" if translated else "")})
    monkeypatch.setattr(recompile, "play", lambda net, slug, log: {"native": True, "message": "played the ROM"})
    client = TestClient(mcp.streamable_http_app(transport_security=security, host="127.0.0.1"), base_url="http://127.0.0.1:6497",
                        headers={"User-Agent": f"Mozilla/5.0 {window.TOKEN_AGENT}secret", "X-Decomp": "1"})
    for runtime, said in (("gba-matched", "played game's C"), ("gba-matched-translated", "played game's C, translated"),
                          ("gba-recomp", "played the ROM")):
        job = client.post("/api/play", json={"slug": "game", "runtime": runtime}).json()["job"]
        for _ in range(100):
            state = client.get(f"/api/job?id={job}").json()
            if state.get("done"):
                break
            time.sleep(0.05)
        assert state["result"]["message"] == said
    answer = client.post("/api/matched-build", json={"slug": "game", "function": "one", "original": True})
    assert answer.json() == {"function": "one", "original": True} and matched_play.original(root) == {"one"}
    assert "press Play first" in client.get("/api/matched-build?slug=game").json()["error"]


# ---- a homemade game, built and run ----

needs_tools = pytest.mark.skipif(
    any(toolchains.installed(t) is None for t in (*matched.TOOLS, "gba-core")) or not (shutil.which("cc") or shutil.which("xcrun")),
    reason="needs agbcc, Arm GNU, Zig, wabt, gba-core and a C compiler")
FRAMES = 600
INPUT = ("30:RIGHT,60:,70:RIGHT+A,71:RIGHT,90:DOWN,120:DOWN+A,121:,150:LEFT,180:A,181:LEFT+B,200:,250:START,251:,300:A,301:,"
         "310:UP,340:A,341:,360:A,361:,400:RIGHT+DOWN,430:A,431:,460:A,461:,500:START,501:,540:A,541:")
STACK = (0x03007C00, 0x03008000)  # where the original keeps saved registers the C has none of


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    yield from build_demo(tmp_path_factory.mktemp("matched"), "MATCHED_CASES", cases=True)


def build_demo(folder: Path, define: str, **how):
    """The demo built with `define` and made into a project whose every function is matched: what a fixture yields."""
    rom = demo_builder().build(folder / "demo", **how)
    image = rom.read_bytes()
    text, header = (DEMO / "play.c").read_text(), f"#define {define} 1\n" + (DEMO / "play.h").read_text()
    with open(folder / "demo" / "demobounce.elf", "rb") as f:
        symbols = [s for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols() if s.name]
    rows = [{"name": s.name, "vram": s["st_value"] & ~1, "size": s["st_size"] or 4, "thumb": bool(s["st_value"] & 1),
             "c": csource.get(text, s.name) if csource.find(text, s.name) else None}
            for s in symbols if s["st_info"]["type"] == "STT_FUNC" and s["st_value"] >> 24 == 8]
    by_name = {r["name"]: r for r in rows}
    original = by_name["checksum"]
    rows.append({**original, "name": "fast_checksum", "vram": 0x03000100, "rom": original["vram"] - 0x08000000,
                 "c": original["c"].replace("checksum", "fast_checksum")})
    for copy in [n for n in ("doubled", "tripled") if n in by_name]:  # two functions that take turns at one address, as overlays do
        base = by_name[copy]
        rows.append({**base, "name": f"ram_{copy}", "vram": 0x03000200, "rom": base["vram"] - 0x08000000,
                     "c": base["c"].replace(f"u32 {copy}(", f"u32 ram_{copy}(")})
    # code for the same address that this game never loads there: its C must not stand in for what is
    rows.append({**by_name["rgb"], "name": "never_loaded", "vram": 0x03000110, "rom": 0, "c": "void never_loaded(void) { for (;;); }"})
    net, root = make_project(folder, image, rows, {s.name: s["st_value"] & ~1 for s in symbols}, header)
    alone = play_headless(root, folder / "alone", None)
    yield net, root, rows, alone, folder
    if hasattr(net, "autosave"):
        net.autosave.close()


def play_headless(root: Path, out: Path, library, **how):
    out.mkdir(exist_ok=True)
    run = headless.run(root / "rom.gba", FRAMES, library=library, inputs=INPUT, dumps={300: out / "300", FRAMES: out / "ram"},
                       pictures={FRAMES: out / "picture"}, audio=out / "sound", log=quiet, **how)
    return run, *((out / name).read_bytes() for name in ("300", "ram", "picture", "sound"))


def differing(a: bytes, b: bytes) -> list[int]:
    """The addresses, outside the stack, where two dumps differ."""
    assert len(a) == len(b) == headless.DUMP_SIZE
    return [at + i for at, size, offset in headless.REGIONS for i in range(size)
            if a[offset + i] != b[offset + i] and not STACK[0] <= at + i < STACK[1]]


@needs_tools
def test_the_demo_plays_from_its_c_as_the_rom_does(demo):
    net, root, rows, (alone, early, ram, picture, sound), folder = demo
    summary = matched_play.build(net, "game", quiet)
    in_c = {r["name"] for r in rows if r["c"]}
    assert len(in_c) > 25 and {f["name"] for f in summary["built"]} == in_c and not summary["refused"]
    assert summary["functions"] == len(rows)
    run, early_c, ram_c, picture_c, sound_c = play_headless(root, folder / "c", matched.library(matched.folder(root)))
    assert not alone.counts, "the ROM alone ran none of it"
    reached = {f["name"] for f in summary["built"] if run.counts[f["vram"]]}
    # that interrupt is never switched on; and C multiplies 64-bit numbers itself, where agbcc calls a function
    # doubled and tripled are only ever run where they are copied to
    assert in_c - reached == {"on_hblank", "__muldi3", "never_loaded", "doubled", "tripled"}, "every other function ran from its C"
    assert run.counts[0x03000200] == 2 * 599, "two functions take turns there, as overlays do"
    assert run.counts[0x03000100] == 599, "a function copied to RAM too, once its own code is there"
    assert run.counts[next(r["vram"] for r in rows if r["name"] == "move_ball")] == 12 * 599
    assert differing(early, early_c) == [] and differing(ram, ram_c) == []
    assert picture == picture_c and len(set(array.array("H", picture))) > 4
    a, b = array.array("h", sound), array.array("h", sound_c)
    assert len(a) == len(b) and any(a)
    wrong = longest = 0
    for x, y in zip(a, b):
        wrong = wrong + 1 if x != y else 0
        longest = max(longest, wrong)
    assert longest <= 256, "the C takes other cycles, so a note may start a moment (at most 2 ms) off, never be another"


@needs_tools
@pytest.mark.skipif(toolchains.installed("mgba") is None, reason="needs the reference emulator")
def test_the_c_draws_and_remembers_what_the_reference_emulator_does(demo, monkeypatch):
    """mGBA's own hardware model, not gba-recomp's. Its first vertical blank comes earlier (it starts where the BIOS leaves the
    screen, gba-core at line 0), so its frame n + 1, given the buttons a frame later, is the other's frame n."""
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    net, root, rows, _, folder = demo
    matched_play.build(net, "game", quiet)
    _, _, ram, picture, _ = play_headless(root, folder / "c", matched.library(matched.folder(root)))
    later = ",".join(f"{int(frame) + 1}:{keys}" for frame, _, keys in (e.partition(":") for e in INPUT.split(",")))
    emulator.run(root / "rom.gba", FRAMES + 1, inputs=later, dumps={FRAMES + 1: folder / "reference"},
                 pictures={FRAMES + 1: folder / "reference.picture"})
    reference = (folder / "reference").read_bytes()
    assert (folder / "reference.picture").read_bytes() == picture
    # each keeps other values in registers a game can't read back (sound, affine), and mGBA what the BIOS left in two more
    registers = {0x04000021, 0x04000027, 0x04000031, 0x04000037, 0x04000062, 0x04000064, 0x04000065, 0x04000089, 0x04000135,
                 0x04000300}
    assert set(differing(ram, reference)) <= registers


@needs_tools
@pytest.mark.parametrize("from_rom", [("make_pair", "make_word", "make_bits", "make_three", "make_mix", "make_bytes"),
                                      ("small_results", "extras", "one_frame")])
def test_c_and_the_rom_agree_on_how_a_small_struct_comes_back(demo, from_rom):
    """Caller and callee on different sides: C that only agrees with itself would pass the whole-game comparison."""
    net, root, rows, (_, _, ram, picture, _), folder = demo
    matched_play.build(net, "game", quiet)
    addresses = [r["vram"] for r in rows if r["name"] in from_rom]
    _, _, mixed, mixed_picture, _ = play_headless(root, folder / f"mixed-{from_rom[0]}",
                                                  matched.library(matched.folder(root)), original=addresses)
    assert differing(ram, mixed) == [] and mixed_picture == picture


@needs_tools
def test_the_functions_the_roms_code_ran_are_counted(demo, monkeypatch):
    net, root, rows, (_, _, ram, picture, _), folder = demo
    out = matched.folder(root)
    change_c(net, "read_keys", "u16 now", 'asm("nop"); u16 now')
    try:
        matched_play.build(net, "game", quiet)
        # headless keeps its counts in a folder of its own: keep them in the build's, as Play does
        monkeypatch.setattr(headless, "environment", lambda tmp, original=(): matched.environment(out, original))
        _, _, counted, counted_picture, _ = play_headless(root, folder / "counted", matched.library(out))
        assert differing(ram, counted) == [] and counted_picture == picture, "counting changes nothing"
        ran = matched.interpreted(out)
        assert ran["read_keys"] == 599 and "move_ball" not in ran, ran
        listed = {f["name"]: f for f in matched_play.listing(net, "game")["functions"]}
        assert listed["read_keys"]["rom_calls"] == 599 and listed["move_ball"]["rom_calls"] is None
        proj = net.project_row("game", sync=False)
        assert matched_play.summary(net, proj)["rom_ran"] == len(ran)
    finally:
        change_c(net, "read_keys", 'asm("nop"); u16 now', "u16 now")


@needs_tools
def test_broken_c_shows_and_its_switch_puts_the_rom_back(demo):
    net, root, rows, (_, _, ram, picture, _), folder = demo
    change_c(net, "move_ball", "* 15 / 16", "* 14 / 16")
    try:
        matched_play.build(net, "game", quiet)
        library = matched.library(matched.folder(root))
        _, _, wrong, wrong_picture, _ = play_headless(root, folder / "wrong", library)
        assert differing(ram, wrong) and wrong_picture != picture
        at = next(r["vram"] for r in rows if r["name"] == "move_ball")
        run, _, right, right_picture, _ = play_headless(root, folder / "right", library, original=[at])
        assert run.counts[at] == 0 and differing(ram, right) == [] and right_picture == picture
    finally:
        change_c(net, "move_ball", "* 14 / 16", "* 15 / 16")


@needs_tools
def test_a_function_that_cant_run_from_c_runs_from_the_rom(demo):
    net, root, rows, (_, _, ram, picture, _), folder = demo
    change_c(net, "read_keys", "u16 now", 'asm("nop"); u16 now')
    try:
        summary = matched_play.build(net, "game", quiet)
        assert [(f["name"], f["why"]) for f in summary["refused"]] == [("read_keys", "it has assembly instructions in its C")]
        _, _, mixed, mixed_picture, _ = play_headless(root, folder / "mixed", matched.library(matched.folder(root)))
        assert differing(ram, mixed) == [] and mixed_picture == picture
    finally:
        change_c(net, "read_keys", 'asm("nop"); u16 now', "u16 now")


@needs_tools
@pytest.mark.parametrize("name, old, new, why", [
    ("recast", "(u32 *)p += 1;", "(u8)at = 1;", "cast of another size or kind"),
    ("tally", "calls++;", "calls += 2;", "where its data is isn't shown"),  # it no longer matches: nothing shows it
    ("fill_wide", "wide->tag = v;", "{ struct { u16 a : 3; } bits; bits.a = v; wide->tag = v + bits.a * 0; }", "bit-fields"),
])
def test_what_still_cant_run_from_c(demo, name, old, new, why):
    net, root, rows, _, folder = demo
    change_c(net, name, old, new)
    try:
        summary = matched_play.build(net, "game", quiet)
        [refused] = [f for f in summary["refused"] if f["name"] == name]
        assert why in refused["why"]
    finally:
        change_c(net, name, new, old)


@needs_tools
@pytest.mark.skipif(toolchains.installed("gba-recomp") is None, reason="needs gba-recomp")
def test_the_c_over_the_translated_rom_runs_as_the_c_over_the_interpreted_one(demo):
    net, root, rows, (alone, early, ram, picture, sound), folder = demo
    matched_play.build(net, "game", quiet)
    run, *_ = play_headless(root, folder / "interpreted", matched.library(matched.folder(root)))
    proj = net.project_row("game", sync=False)
    with matched_play._translation(net, "game", proj, True, quiet, lambda: False) as translation:
        assert matched_play.build(net, "game", quiet, translated=translation)["translated"]
    library = matched.library(matched.folder(root), True)
    both, early_t, ram_t, picture_t, sound_t = play_headless(root, folder / "translated", library)
    a, b = array.array("h", sound), array.array("h", sound_t)
    wrong = longest = 0
    for x, y in zip(a, b):
        wrong = wrong + 1 if x != y else 0
        longest = max(longest, wrong)
    assert len(a) == len(b) and longest <= 256, "the same sound, a note starting at most a moment off"
    assert both.counts == run.counts, "every call that reached the C still does, and none reaches it twice"
    assert differing(early, early_t) == [] and differing(ram, ram_t) == [] and picture_t == picture
    # a function switched off runs as its translation, which calls the C of the others (and doesn't jump into its own
    # translation of them), and the functions that take turns at one address still do
    library_c = matched.library(matched.folder(root))
    at = [r["vram"] for r in rows if r["name"] in ("one_frame", "ram_twice")]
    interpreted, *_ = play_headless(root, folder / "switched-interpreted", library_c, original=at)
    off, _, ram_off, picture_off, _ = play_headless(root, folder / "switched", library, original=at)
    assert off.counts == interpreted.counts and off.counts[at[0]] == 0 and off.counts[run_address(rows, "move_ball")]
    assert differing(ram, ram_off) == [] and picture_off == picture


def run_address(rows, name):
    return next(r["vram"] for r in rows if r["name"] == name)


@needs_tools
def test_one_functions_calls_are_recorded_the_same_both_ways(demo):
    net, root, rows, _, folder = demo
    matched_play.build(net, "game", quiet)
    at = next(r["vram"] for r in rows if r["name"] == "place_ball") | 1
    alone, c = (headless.run(root / "rom.gba", 260, library=library, inputs=INPUT, record=(at, 50), log=quiet).calls
                for library in (None, matched.library(matched.folder(root))))
    assert len(alone) == len(c) == 24
    assert [(x["args"], x["stack"][:2]) for x in alone] == [(x["args"], x["stack"][:2]) for x in c]


def test_the_port_build_can_be_the_first_module_loaded():
    """It imports the consoles, and this console's build imports it back: whichever comes first has to load."""
    done = subprocess.run([sys.executable, "-c", "import decompnet.port.wasm.build"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_stop_ends_a_tool_that_is_already_running(tmp_path):
    """Stop used to wait for the compiles already begun: minutes each for the ROM's translation on a busy computer."""
    script = "import pathlib, sys, time; pathlib.Path('began').touch(); time.sleep(60)"
    began = time.monotonic()
    with pytest.raises(pipeline.BuildError, match="Stopped"):
        pipeline._run([sys.executable, "-c", script], tmp_path, stop=(tmp_path / "began").exists)
    assert time.monotonic() - began < 30
    # and one that isn't stopped gives back what it printed, more than a pipe holds
    done = pipeline._run([sys.executable, "-c", "print('x' * 300000); raise SystemExit(3)"], tmp_path, stop=lambda: False)
    assert done.returncode == 3 and len(done.stdout.strip()) == 300000
