"""A GBA game compiled for this computer itself (consoles/gba/native, app/native_port.py): what the C, its layouts and the report
become without any tool; and, where the tools are installed (CI has none), what a check reports and, on a Mac, a homemade game
(projects/demo-gba-play) played beside the reference emulator."""
import bisect
import sys
import time

import pytest
from starlette.testclient import TestClient

from decompnet import toolchains
from decompnet.app import matched_play, native_port, window
from decompnet.app.server import build as build_app
from decompnet.consoles.gba import emulator, labels, native
from decompnet.consoles.gba.native import dispatch, lower, pipeline
from decompnet.consoles.gba.native.place import Placement, bios_call
from decompnet.network import NetworkError
from decompnet.port.readiness import readiness
from decompnet.port.wasm import play as games
from tests.test_gba_matched import DEMO, FRAMES, INPUT, change_c, demo_builder, make_project, quiet

# ---- with no tool ----


def test_a_pointer_in_memory_is_the_consoles_four_bytes():
    assert lower.in_memory("{ ptr, i8, [3 x ptr] }") == "{ i32, i8, [3 x i32] }"
    body = ["  %p = alloca ptr, align 4", "  %q = alloca ptr, align 4", "  store ptr null, ptr %p, align 4",
            "  %1 = load ptr, ptr %p, align 4", "  call void @f(ptr %q)", "  %2 = load ptr, ptr %q, align 4"]
    assert lower.Module.pointers(body) == {"%p"}, "%q's address goes to a function, which writes four bytes there"
    module = lower.Module("", None)
    module.plain = {"%p"}
    assert module.typed(body[0]) == body[0] and module.typed(body[1]) == "  %q = alloca i32, align 4"
    assert module.typed("  %a = getelementptr inbounds { ptr, i32 }, ptr %b, i32 0, i32 1") == \
        "  %a = getelementptr inbounds { i32, i32 }, ptr %b, i32 0, i32 1"


def test_a_bios_stub_is_read_from_its_bytes():
    assert bios_call(bytes.fromhex("0022 05df 7047"), True) == [("set", 2, 0), ("swi", 5)]
    assert bios_call(bytes.fromhex("06df 081c 7047"), True) == [("swi", 6), ("result",)]
    assert bios_call(bytes.fromhex("0121 7047"), True) is None, "it calls nothing"
    assert bios_call(bytes.fromhex("05df 0168 7047"), True) is None


def test_the_games_start_is_where_the_start_up_code_jumps():
    word = lambda v: v.to_bytes(4, "little")  # noqa: E731
    image = word(0xEA00002E) + bytes(0xBC) + word(0xE59F1008) + word(0xE1A0E00F) + word(0xE12FFF11) + word(0) + word(0x08000201) + bytes(0x200)
    assert pipeline.entered(image) == 0x08000201
    assert pipeline.entered(bytes(64)) is None


def test_the_save_is_this_modes_own(tmp_path):
    rom, out = tmp_path / "rom.gba", tmp_path / "build"
    out.mkdir()
    rom.with_suffix(".sav").write_bytes(b"first")
    assert native.save(out, rom).read_bytes() == b"first"
    rom.with_suffix(".sav").write_bytes(b"later")
    assert native.save(out, rom).read_bytes() == b"first"


def placed(data, functions=(), addresses=None, image=bytes(0x200)):
    addresses = {"start": 0x08000000, **(addresses or {})}
    facts = {"start.c": {"data": data, "defines": ["start"], "signatures": {"start": {"params": [], "extends": [], "returns": "void",
                                                                                     "returned": "void"}}, "calls": ["helper"]}}
    rows = [{"name": "start", "vram": 0x08000000, "size": 4, "thumb": True, "code": image[:4], "status": "matched"}, *functions]
    order = sorted(addresses.values())
    return Placement(facts, rows, addresses.get, lambda at: next((a for a in order if a > at), None), image)


def datum(**over):
    return {"size": 4, "open": False, "how": "needs", **over}


def test_data_is_where_the_console_has_it_or_only_the_cs():
    helper = {"name": "helper", "vram": 0x08000010, "size": 4, "thumb": True, "code": b"\1\2\3\4", "status": "open"}
    table = bytes(0x100) + (0x08000011).to_bytes(4, "little") + bytes(0xFC)
    place = placed({"g_plain": datum(), "g_table": datum(open=True), "g_own": datum(size=12, how="defines"), "g_lost": datum()}, [helper],
                   {"g_plain": 0x02000000, "g_table": 0x08000100, "g_end": 0x08000110}, table)
    assert place.data("g_plain") == f"inttoptr (i32 {0x02000000} to ptr)" and place.data("g_table") == f"inttoptr (i32 {0x08000100} to ptr)"
    assert place.data("g_own") == "@game__g_own" and place.free == {"g_own": 12}
    assert place.functions_in("g_table") == ["helper"], "what a table in the ROM holds is reached"
    place.needed(["start"])
    assert {n: m["kind"] for n, m in place.missing.items() if m["needed"]} == {"g_lost": "address", "helper": "open"}


def test_assembly_is_translated_and_what_is_only_unmatched_is_not():
    add = {"name": "helper", "vram": 0x08000010, "size": 4, "thumb": True, "code": bytes.fromhex("0818 7047"), "status": "asm"}
    image = bytes(0x10) + add["code"] + bytes(0x1EC)
    place = placed({}, [add], image=image)
    place.needed(["start"])
    assert place.supplied["helper"] == ("assembly",) and place.link("helper")[1]["params"] == ["i64"] * 8 and not place.missing
    assert "raw__helper(&g)" in place.translation.source()
    assert placed({}, [{**add, "name": "_call_via_r3"}], image=image).supplied["_call_via_r3"] == ("assembly",), "C may call it by name"
    place = placed({}, [{**add, "status": "open"}], image=image)
    place.needed(["start"])
    assert "helper" not in place.supplied and place.missing["helper"]["kind"] == "open"
    place = placed({}, [{**add, "code": b"\xff\xff\xff\xff"}], image=bytes(0x10) + b"\xff\xff\xff\xff" + bytes(0x1EC))
    place.needed(["start"])
    assert place.missing["helper"]["kind"] == "asm" and "no GBA has, FFFF" in place.missing["helper"]["why"]


# the demo's interrupt handler (projects/demo-gba-play/crt0.s, CC0) as it assembles, with its pool: irq_table at 0x08000D58
HANDLER = bytes.fromhex(
    "0133a0e3023c83e2002093e5221802e0b210c3e158209fe5b000d2e1010080e1b000c2e100004fe101402de91f00a0e300f021e100402de938209fe5"
    "040011e3082092150200001a020011e304209215002092050fe0a0e112ff2fe10040bde89200a0e300f021e10140bde800f06fe11eff2fe1f87f0003"
    "580d0008")


def test_the_interrupt_handler_is_read_for_what_it_does():
    at = 0x150
    table = dispatch.analyse(bytes(at) + HANDLER, 0x08000000 + at)
    assert table.slots[:3] == [0x08000D58, 0x08000D5C, 0x08000D60], "one C function for each of the three"
    assert table.order[:3] == [2, 1, 0], "the line match before the horizontal blank before the vertical"
    assert table.notes[0] == 1 and table.clears_all, "it notes the interrupt for IntrWait and acknowledges all pending"
    assert dispatch.analyse(bytes.fromhex("1eff2fe1"), 0x08000000) is None, "it calls nothing"
    assert dispatch.analyse(bytes.fromhex("feffffeb1eff2fe1"), 0x08000000) is None, "a call of its own isn't followed"


def test_a_handler_that_counts_through_the_bits_is_read_too():
    # the other common shape: test each bit in turn, the table's offset growing by four, and acknowledge the one found
    words = [0xE3A03301, 0xE2833C02, 0xE5932000, 0xE0021822, 0xE3A02000, 0xE2110001, 0x1A000002, 0xE2822004, 0xE2110002,
             0xE2822000, 0xE1C300B2, 0xE59F1008, 0xE0811002, 0xE5910000, 0xE12FFF10, 0x03003000]
    table = dispatch.analyse(b"".join(w.to_bytes(4, "little") for w in words), 0x08000000)
    assert table.slots[:2] == [0x03003000, 0x03003004] and table.order[:2] == [0, 1] and not any(table.notes)


def test_saved_c_that_names_what_the_project_lacks_is_left_out():
    facts = {name: {"data": data, "defines": [name], "signatures": {name: {}}, "calls": calls} for name, data, calls in (
        ("matched", {"g_table": datum()}, ["other", "guess", "unknown"]), ("other", {"g_table": datum(size=8)}, []),
        ("guess", {}, ["made_up"]), ("unknown", {"g_nowhere": datum()}, []))}
    rows = [{"name": n, "vram": 0x08000000 + 4 * i, "size": 4, "thumb": True, "code": bytes(4), "status": "open"}
            for i, n in enumerate(facts)]
    place = Placement(facts, rows, {"g_table": 0x02000000}.get, lambda at: None, bytes(64), guesses={"other", "guess", "unknown"})
    assert set(place.rejected) == {"guess", "unknown"}, "another idea of a datum is no harm: its bytes are the console's"


def test_a_label_in_saved_c_is_placed_by_the_address_in_its_name():
    """Machine drafts name the words of literal pools by where they are (_0800XXXX): nothing in the project has those names,
    so saved C using them was left out. A call to one is a jump into code, which stays refused."""
    assert labels.address("_08000124") == 0x08000124 and labels.address("gUnk_03001234") == 0x03001234
    assert labels.address("_8000124") == 0x08000124
    assert labels.address("_12345678") is None and labels.address("sub_08000124_b") is None and labels.address("g_x") is None
    resolve = labels.resolver({"g_x": 0x02000000, "_08000124": 0x02000010}.get)
    assert resolve("_08000124") == 0x02000010, "the project's own names come first"
    facts = {name: {"data": data, "defines": [name], "signatures": {name: {}}, "calls": calls} for name, data, calls in (
        ("reads", {"_08000020": datum()}, []), ("jumps", {}, ["_08000022"]))}
    rows = [{"name": n, "vram": 0x08000000 + 4 * i, "size": 4, "thumb": True, "code": bytes(4), "status": "open"}
            for i, n in enumerate(facts)]
    place = Placement(facts, rows, labels.resolver({}.get), lambda at: None, bytes(64), guesses={"reads", "jumps"})
    assert set(place.rejected) == {"jumps"} and "where no function starts" in place.rejected["jumps"]
    assert place.data("_08000020") == f"inttoptr (i32 {0x08000020} to ptr)"


def test_a_library_function_with_a_stand_in_needs_no_c(monkeypatch):
    for module in (sys.modules[Placement.__module__], pipeline):
        monkeypatch.setattr(module, "identify", lambda code: {"name": "GAX_fx"})
    rows = [{"name": "sub_1", "vram": 0x08000000, "size": 4, "thumb": True, "code": b"\1\2\3\4", "status": "open"}]
    place = Placement({}, rows, {}.get, lambda at: None, bytes(64))
    assert place.supplied == {"sub_1": ("standin", "GAX_fx")} and not pipeline.guessable(b"\1\2\3\4")


# ---- the app's side ----

ROWS = [{"name": "one", "vram": 0x08000000, "size": 4, "thumb": True, "c": "int one(void) { return 1; }"},
        {"name": "two", "vram": 0x08000004, "size": 4, "thumb": True, "c": None}]


def symbol_table(net, symbols):
    order = sorted(set(symbols.values()))
    table = type("Symbols", (), {"resolve": staticmethod(symbols.get), "by_name": {},
                                 "next_after": staticmethod(lambda at: next(iter(order[bisect.bisect_right(order, at):]), None))})()
    net.symbols = lambda pid: table


@pytest.fixture
def small(tmp_path, monkeypatch):
    net, root = make_project(tmp_path, bytes(64), ROWS, {}, "typedef int s32;")
    symbol_table(net, {})
    monkeypatch.setattr(native, "refusal", lambda: None)
    yield net, root
    games.stop("game")
    if hasattr(net, "autosave"):
        net.autosave.close()


def proofs_with(net, real):
    """`_proofs` for a console that has a behaviour check, whatever the test's project has installed."""

    def run(*args):
        console = net.console(args[2])
        checks, console.emulator_checks = console.emulator_checks, {*console.emulator_checks, "behaviour"}
        try:
            return real(*args)
        finally:
            console.emulator_checks = checks

    return run


def result(undefined=0, linked=True):
    missing = [{"name": "two", "kind": "open", "why": "it isn't matched yet", "users": 1, "example": "one"}] * undefined
    return {"pc": {"target": "x", "total": 1, "ok": 1, "warned": 0, "failed": 0, "kinds": [], "failures": []},
            "link": {"functions": 1, "unread": 0, "zeroed": 0, "undefined": undefined, "provided": 0, "duplicates": [], "missing": missing,
                     "groups": [{"kind": "open", "about": "functions not matched yet", "symbols": 1, "examples": ["two"], "users": 1}] * undefined},
            "data": {}, "linked": linked}


def direct(net):
    with net.progress.view():
        report = readiness(net, "game")
    [mode] = [m for m in report["build_modes"] if m["id"] == "direct"]
    return report, mode["runtimes"][0]


def test_the_mode_is_offered_once_nothing_is_missing(small, monkeypatch):
    net, root = small
    report, runtime = direct(net)
    assert report["native_port"] and report["pc"] is None and not runtime["playable"]
    assert runtime["missing"] == ["Compiles for a PC (Compile for PC)"] and not runtime["exportable"]
    assert not any("kit" in line for line in report["blockers"]), report["blockers"]
    seen = {}

    def stand_in(project, out, **how):
        seen["project"] = project
        return result(*seen["answer"])

    monkeypatch.setattr(native, "_build", stand_in)
    (root / "port" / "native").mkdir(parents=True)
    (root / "port" / "native" / "own.c").write_text("void two(void) {}")
    seen["answer"] = (1, False)
    assert "1 functions not matched yet" in native_port.check(net, "game", quiet)["message"]
    assert [(f["name"], "c" in f, f["status"]) for f in seen["project"].functions] == [("one", True, "matched"), ("two", False, "open")]
    assert seen["project"].extra == {"own.c": "typedef int s32;\nvoid two(void) {}\n"}, "with the game's header"
    report, runtime = direct(net)
    assert report["pc"]["ok"] == 1 and report["link"]["missing"][0]["name"] == "two" and runtime["missing"] == ["Links for a PC"]
    with pytest.raises(NetworkError, match="can't be linked for this computer yet: 1 functions not matched yet"):
        native_port.play(net, "game", quiet)
    seen["answer"] = (0, True)
    assert native_port.check(net, "game", quiet)["linked"] and direct(net)[1]["playable"]
    monkeypatch.setattr(native, "refusal", lambda: "Only on macOS.")
    seen["answer"] = (0, False)
    assert native_port.check(net, "game", quiet)["message"].endswith("Everything the game reaches is there. Only on macOS.")
    assert direct(net)[1]["missing"] == ["Only on macOS"]


def test_saved_c_runs_but_is_never_matched(small, monkeypatch):
    net, root = small
    pid = net.project_row("game", sync=False)["id"]
    with net.store.tx() as db:
        [fid] = db.execute("SELECT id FROM functions WHERE name='two'").fetchone()
        for score, source, compiled in ((5, "void two(void) { wrong(); }", 1), (7, "void two(void) { right(); }", 1),
                                        (1, "void two(void) {", 0)):
            db.execute("INSERT INTO attempts(function_id,score,compiled,source) VALUES(?,?,?,?)", (fid, score, compiled, source))
    seen, compared = {}, []

    def compare(net, slug, sources, vis, input, work, calls=3, log=print):
        compared.append(dict(sources))
        return {name: "differs" if "wrong" in text else "same" for name, text in sources.items()}

    monkeypatch.setattr(native_port.behaviour, "attempts", compare)
    monkeypatch.setattr(native_port, "_proofs", proofs_with(net, native_port._proofs))
    monkeypatch.setattr(native, "_build", lambda project, out, **how: (seen.setdefault("project", project), result())[1])
    native_port.check(net, "game", quiet)
    [two] = [f for f in seen["project"].functions if f["name"] == "two"]
    assert [c["proven"] for c in two["attempts"]] == [True] and "right" in two["attempts"][0]["c"], "the wrong one is never used"
    assert [list(c.values())[0] for c in compared] == ["void two(void) { wrong(); }", "void two(void) { right(); }"]
    assert net.project_store(pid).one("SELECT status, matched_source FROM functions WHERE name='two'")["status"] == "open"
    seen.clear()
    native_port.check(net, "game", quiet)
    assert len(compared) == 2, "the verdicts are kept until the C changes"


def test_a_function_with_no_saved_c_gets_the_machine_draft(small, monkeypatch):
    net, root = small
    pid = net.project_row("game", sync=False)["id"]
    asked, seen = [], {}

    def draft(row, proj):
        asked.append(row["name"])
        with net.project_store(pid).tx() as db:
            db.execute("UPDATE functions SET seed='void two(void) { drafted(); }' WHERE id=?", (row["id"],))

    monkeypatch.setattr(net, "can_draft", lambda proj: True)
    monkeypatch.setattr(net, "_seed_for", draft)
    monkeypatch.setattr(native_port.behaviour, "attempts", lambda *a, **how: {})
    monkeypatch.setattr(native_port, "_proofs", proofs_with(net, native_port._proofs))
    monkeypatch.setattr(native, "_build", lambda project, out, **how: (seen.setdefault("project", project), result())[1])
    native_port.check(net, "game", quiet)
    [two] = [f for f in seen["project"].functions if f["name"] == "two"]
    assert asked == ["two"] and "drafted" in two["attempts"][0]["c"] and not two["attempts"][0]["proven"]
    row = net.project_store(pid).one("SELECT status, matched_source, attempts FROM functions WHERE name='two'")
    assert (row["status"], row["matched_source"], row["attempts"]) == ("open", None, 0)


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a script")
def test_play_opens_the_program_and_the_page_asks_for_it(small, tmp_path, monkeypatch):
    net, root = small
    program = tmp_path / "game-program"
    program.write_text(f"#!{sys.executable}\nimport time\nprint('STATUS playing', flush=True); time.sleep(60)\n")
    program.chmod(0o755)
    monkeypatch.setattr(native, "_build", lambda project, out, **how: result())
    monkeypatch.setattr(native, "program", lambda out, window=False: program)
    (tmp_path / ".decomp").mkdir()
    mcp, _, security, _ = build_app(net, tmp_path / ".decomp", 6497, "secret")
    client = TestClient(mcp.streamable_http_app(transport_security=security, host="127.0.0.1"), base_url="http://127.0.0.1:6497",
                        headers={"User-Agent": f"Mozilla/5.0 {window.TOKEN_AGENT}secret", "X-Decomp": "1"})

    def finished(url, body):
        job = client.post(url, json=body).json()["job"]
        for _ in range(200):
            state = client.get(f"/api/job?id={job}").json()
            if state["state"] != "running":
                return state
            time.sleep(0.05)
        raise AssertionError(f"the job didn't end: {state}")

    assert finished("/api/pc-compile", {"slug": "game"})["result"]["linked"]
    played = finished("/api/play", {"slug": "game", "runtime": "gba-native", "build_mode": "direct"})
    assert "program of this computer" in played["result"]["message"], played
    assert games.running_result("game") == {"url": None, "native": True}
    assert client.post("/api/play", json={"slug": "game", "stop": True}).json()["stopped"]


# ---- a homemade game, checked and played ----

needs_tools = pytest.mark.skipif(any(toolchains.installed(t) is None for t in (*pipeline.CHECK_TOOLS, "mgba")),
                                 reason="needs agbcc, Arm GNU, Zig and the reference emulator")
needs_mac = pytest.mark.skipif(sys.platform != "darwin", reason="the native port links on macOS only so far")
STACK = (0x03007C00, 0x03007FF0)
TIMED = {0x02000014}  # a line the game waits for, reached or not by a few cycles


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    from elftools.elf.elffile import ELFFile

    from decompnet.forks import csource
    folder = tmp_path_factory.mktemp("native")
    image = demo_builder().build(folder / "demo").read_bytes()
    text, header = (DEMO / "play.c").read_text(), (DEMO / "play.h").read_text()
    with open(folder / "demo" / "demobounce.elf", "rb") as f:
        found = [s for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols() if s.name]
    symbols = {s.name: s["st_value"] & ~1 for s in found}
    order = sorted(set(symbols.values()))
    rows = []
    for s in found:
        at = s["st_value"] & ~1
        if at >> 24 == 8 and (s["st_info"]["type"] == "STT_FUNC" or s.name == "irq_handler"):
            rows.append({"name": s.name, "vram": at, "size": s["st_size"] or order[bisect.bisect_right(order, at)] - at,
                         "thumb": bool(s["st_value"] & 1), "c": csource.get(text, s.name) if csource.find(text, s.name) else None})
    # data for `tricks`: two nodes in the ROM that point at each other, and room in RAM
    nodes = 0x08000000 + (len(image) + 3 & ~3)
    image = image.ljust(nodes - 0x08000000, b"\0")
    image += b"".join(v.to_bytes(4, "little") for v in (nodes + 12, 3, 100, nodes, 4, 200)) + b"SRAM_V113\0\0\0"
    symbols |= {"rom_nodes": nodes, "rom_after": nodes + 24, "g_nodes": 0x02030000, "g_node": 0x02030020, "g_after": 0x02030024}
    net, root = make_project(folder, image, rows, symbols, header)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='asm' WHERE status='open'")
    symbol_table(net, symbols)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    yield net, root, folder
    monkeypatch.undo()
    if hasattr(net, "autosave"):
        net.autosave.close()


def own_c(root, name="interrupt.c"):
    (root / "port" / "native").mkdir(parents=True, exist_ok=True)
    (root / "port" / "native" / name).write_text((DEMO / "port" / "native" / name).read_text())


def run_native(root, out, *arguments, **how):
    """The windowless program, built beside the window's."""
    out.mkdir(exist_ok=True)
    program = pipeline.program(native.folder(root))
    done = pipeline._run([program, root / "rom.gba", *arguments], out, timeout=120)
    return done


def headless_build(net):
    result = native_port._build(net, "game", quiet, lambda: False, False)
    assert result["linked"], result["link"]["missing"]
    return result


@needs_tools
def test_a_check_says_exactly_what_is_missing(demo):
    net, root, _ = demo
    with net.store.tx() as db:
        db.execute("UPDATE functions SET matched_source=replace(matched_source,'u16 now','asm(\"nop\"); u16 now') WHERE name='read_keys'")
        db.execute("UPDATE functions SET status='open' WHERE name='rgb'")
    try:
        report = native_port._build(net, "game", quiet, lambda: False, False)
        assert [f["name"] for f in report["pc"]["failures"]] == ["read_keys"] and report["pc"]["failures"][0]["kinds"] == ["assembly"]
        assert {m["name"]: m["kind"] for m in report["link"]["missing"]} == {"rgb": "open"}
        assert report["linked"] == (sys.platform == "darwin"), "what is missing stops the game there"
        if report["linked"]:
            assembly = (root / "build" / "gba-native" / "o" / "assembly.c").read_text(encoding="utf-8")
            assert "void raw__read_keys(struct port_regs *g) {" in assembly, "matched C with assembly in it runs as its instructions do"
    finally:
        with net.store.tx() as db:
            db.execute("UPDATE functions SET status='matched' WHERE name='rgb'")
        change_c(net, "read_keys", 'asm("nop"); u16 now', "u16 now")


@needs_tools
@needs_mac
def test_the_demo_draws_and_remembers_what_the_reference_emulator_does(demo):
    net, root, folder = demo
    own_c(root)
    headless_build(net)
    frames, out = (30, 300, FRAMES), folder / "played"
    wanted = [x for n in frames for x in ("--dump", f"{n}:{out / f'{n}.ram'}", "--picture", f"{n}:{out / f'{n}.picture'}")]
    done = run_native(root, out, "--frames", FRAMES, "--input", INPUT, "--audio", out / "sound", *wanted)
    assert done.returncode == 0 and "error" not in done.stdout and "finding" not in done.stdout, done.stdout
    emulator.run(root / "rom.gba", FRAMES, inputs=INPUT, dumps={n: folder / f"{n}.ram" for n in frames},
                 pictures={n: folder / f"{n}.picture" for n in frames})
    for n in frames:
        assert (out / f"{n}.picture").read_bytes() == (folder / f"{n}.picture").read_bytes(), n
        ours, theirs = (out / f"{n}.ram").read_bytes(), (folder / f"{n}.ram").read_bytes()
        different = {emulator.address_of(i) for i in range(len(ours)) if ours[i] != theirs[i]}
        assert {a for a in different if not STACK[0] <= a < STACK[1]} <= TIMED, n
    assert any((out / "sound").read_bytes())


@needs_tools
def test_an_assigned_to_cast_compiles_here_too(demo):
    """The matched build's rewrite (matched/pipeline.clang) is this port's as well."""
    net, root, _ = demo
    change_c(net, "read_keys", "u16 now", "u8 *at = 0, *end = ((u16 *)at += 1); u16 now")
    try:
        report = native_port._build(net, "game", quiet, lambda: False, False)
        assert not report["pc"]["failures"], report["pc"]["failures"]
    finally:
        change_c(net, "read_keys", "u8 *at = 0, *end = ((u16 *)at += 1); u16 now", "u16 now")


@needs_tools
@needs_mac
def test_wrong_c_shows(demo):
    net, root, folder = demo
    own_c(root)
    change_c(net, "move_ball", "* 15 / 16", "* 14 / 16")
    try:
        headless_build(net)
        out = folder / "wrong"
        run_native(root, out, "--frames", 300, "--input", INPUT, "--picture", f"300:{out / 'picture'}")
        emulator.run(root / "rom.gba", 300, inputs=INPUT, pictures={300: folder / "right"})
        assert (out / "picture").read_bytes() != (folder / "right").read_bytes()
    finally:
        change_c(net, "move_ball", "* 14 / 16", "* 15 / 16")


@needs_tools
@needs_mac
def test_the_demo_plays_as_far_as_its_c_goes(demo, monkeypatch):
    """One function's match taken away: the game stops at it, naming it and its caller; with C saved for it that doesn't match,
    it runs, counted apart. The interrupt handler is the port's own (the demo's is assembly in the start-up code)."""
    net, root, folder = demo
    (root / "port" / "native" / "interrupt.c").unlink(missing_ok=True)  # another test's C for the handler
    text = net.project_store(net.project_row("game", sync=False)["id"]).one("SELECT matched_source AS c FROM functions WHERE name='move_ball'")["c"]
    monkeypatch.setattr(native_port, "_draft_missing", lambda *a: None)  # (the machine draft would stand in for it)
    with net.store.tx() as db:
        db.execute("UPDATE functions SET status='open', matched_source=NULL WHERE name='move_ball'")
    try:
        report = headless_build(net)
        assert report["link"]["undefined"] == 1 and report["link"]["handler"]
        [stop] = [s for s in report["trial"]["stops"] if s["name"] == "move_ball"]
        assert stop == report["trial"]["stops"][0]
        done = run_native(root, folder / "stopped", "--frames", 300, "--input", INPUT)
        assert done.returncode == 3 and f"reached move_ball, which has no C in this port (called by {stop['caller']}" in done.stdout
        with net.store.tx() as db:
            db.execute("INSERT INTO attempts(function_id,score,compiled,source) "
                       "SELECT id, 4, 1, ? FROM functions WHERE name='move_ball'", (text,))
            db.execute("INSERT INTO attempts(function_id,score,compiled,source) "  # a better score, but it names what isn't there
                       "SELECT id, 1, 1, ? FROM functions WHERE name='move_ball'",
                       (text + "\nvoid beside(void) { extern int nowhere_at_all; nowhere_at_all = 1; }",))
        report = headless_build(net)
        assert report["link"]["undefined"] == 0 and report["link"]["c"]["unproven"] + report["link"]["c"]["proven"] == 1
        out = folder / "saved"
        done = run_native(root, out, "--frames", 300, "--input", INPUT, "--picture", f"300:{out / 'picture'}")
        assert done.returncode == 0 and "error" not in done.stdout, done.stdout
        emulator.run(root / "rom.gba", 300, inputs=INPUT, pictures={300: folder / "right"})
        assert (out / "picture").read_bytes() == (folder / "right").read_bytes(), "the interrupts too"
    finally:
        with net.store.tx() as db:
            db.execute("DELETE FROM attempts")
            db.execute("UPDATE functions SET status='matched', matched_source=? WHERE name='move_ball'", (text,))


TRICKS = """
struct Node { struct Node *next; u8 tag; u32 value; };
extern const struct Node rom_nodes[];
extern struct Node g_nodes[2];
extern struct Node *g_node;
#define OUT ((volatile u32 *)0x02038000)
static u32 twice(u32 x) { return x * 2; }
u32 shifted(u32 x, u32 by) { return x << by; }
s32 divided(s32 a, s32 b) { return a / b; }
int main(void) {
    u32 raw, words[4], copied[4]; s32 i; struct Node *heap = (struct Node *)0x02031000; const struct Node *n = rom_nodes;
    OUT[0] = n->next->value + n->next->next->tag;                      /* pointers in the ROM's own data */
    g_nodes[0] = rom_nodes[0]; g_nodes[1] = *g_nodes[0].next;          /* whole structs, pointers and all */
    OUT[1] = g_nodes[0].value + (g_nodes[1].next == rom_nodes);
    raw = (u32)&g_nodes[1]; g_node = (struct Node *)raw; g_node->value = 7;   /* a pointer kept in 32 bits */
    OUT[2] = g_nodes[1].value;
    *(struct Node **)0x02030200 = &g_nodes[0];                         /* and in the console's own memory */
    OUT[3] = (*(struct Node **)0x02030200)->tag;
    heap->next = heap + 1; heap[1].value = 9; OUT[4] = heap->next->value;
    for (i = 0; i < 4; i++) words[i] = i + 40;                         /* DMA from the stack, to the stack */
    dma_copy(words, copied, 4);
    OUT[5] = copied[0] + copied[3];
    OUT[6] = shifted(1, 33) + shifted(3, 32);                          /* the ARM gives 0 */
    OUT[7] = divided(-7, 2);
    OUT[8] = ((u32 (*)(u32))twice)(21);
    OUT[9] = ((u32)irq_table[0] & ~1) == ((u32)on_vblank & ~1);
    for (i = 0; i < 8; i++) ((volatile u8 *)0x0E000000)[i] += i + 1;   /* the save */
    OUT[10] = ((volatile u8 *)0x0E000000)[7];
    for (;;) vblank_intr_wait();
}
"""


@needs_tools
@needs_mac
def test_pointers_and_the_save_work_as_on_the_console(demo):
    net, root, folder = demo
    own_c(root)
    (root / "port" / "native" / "tricks.c").write_text(TRICKS.replace("for (;;) vblank_intr_wait();", "IE = 1; DISPSTAT = 8; IME = 1; for (;;) vblank_intr_wait();"))
    try:
        headless_build(net)
        out, save = folder / "tricks", folder / "game.sav"
        for expected in (7, 15):  # the second game reads the first one's save
            done = run_native(root, out, "--frames", 5, "--dump", f"5:{out / 'ram'}", "--save", save)
            assert done.returncode == 0, done.stdout
            memory = (out / "ram").read_bytes()
            values = [int.from_bytes(emulator.read(memory, 0x02038000 + 4 * i, 4), "little") for i in range(11)]
            assert values == [203, 101, 7, 3, 9, 83, 0, 0xFFFFFFFD, 42, 1, values[10]]
        assert save.stat().st_size == 0x8000 and values[10] == (first := save.read_bytes()[7]) and first % 8 == 7
        assert int.from_bytes(emulator.read(memory, 0x02030000, 4), "little") >> 24 == 8, "a dump has the console's own pointers"
    finally:
        (root / "port" / "native" / "tricks.c").unlink()


EEPROM = """
#define OUT ((volatile u32 *)0x02038000)
#define READ ((u16 (*)(u16, u16 *))move_ball)      /* the test names these functions as the SDK's */
#define WRITE ((u16 (*)(u16, const u16 *))draw_board)
#define VERIFY ((u16 (*)(u16, const u16 *))beep)
int main(void) {
    u16 block[4], back[4]; s32 i, k; static const u16 at[3] = {2, 63, 700};
    for (k = 0; k < 3; k++) {
        READ(at[k], back); OUT[k] = back[0] | back[3] << 16;           /* what an earlier game saved */
        for (i = 0; i < 4; i++) block[i] = 0x1200 + k * 16 + i;
        WRITE(at[k], block); READ(at[k], back);
        OUT[3 + k] = back[0] | back[3] << 16;
        OUT[6 + k] = VERIFY(at[k], block); block[2]++;
        OUT[9 + k] = VERIFY(at[k], block) != 0;
    }
    IE = 1; DISPSTAT = 8; IME = 1; for (;;) vblank_intr_wait();
}
"""


@needs_tools
@needs_mac
def test_an_eeprom_save_keeps_every_block_past_the_small_chips_too(demo, monkeypatch):
    """The stand-ins wrote straight into mGBA's data, of which a new save has only the small chip's 512 bytes: a block after
    them never reached the file."""
    net, root, folder = demo
    own_c(root)
    (root / "port" / "native" / "eeprom.c").write_text(EEPROM)
    store = net.project_store(net.project_row("game", sync=False)["id"])
    named = {"move_ball": "ReadEepromDword", "draw_board": "ProgramEepromDword", "beep": "VerifyEepromDword"}
    image = (root / "rom.gba").read_bytes()
    code = {image[(at := r["vram"] - 0x08000000):at + r["size"]]: named[r["name"]]
            for r in store.all("SELECT name, vram, size FROM functions") if r["name"] in named}
    with net.store.tx() as db:
        kept = {n: db.execute("SELECT matched_source FROM functions WHERE name=?", (n,)).fetchone()[0] for n in named}
        db.execute("UPDATE functions SET status='open', matched_source=NULL WHERE name IN ('move_ball','draw_board','beep')")
    for module in (sys.modules[Placement.__module__], pipeline):
        monkeypatch.setattr(module, "identify", lambda c: {"name": code[c]} if c in code else None)
    try:
        headless_build(net)
        out, save = folder / "eeprom", folder / "eeprom.sav"
        written = [0x12030000 + 0x1200 + k * 0x100010 for k in range(3)]
        for before in ([0xFFFFFFFF] * 3, written):  # the second game reads the first one's save
            done = run_native(root, out, "--frames", 5, "--dump", f"5:{out / 'ram'}", "--save", save)
            assert done.returncode == 0, done.stdout
            memory = (out / "ram").read_bytes()
            values = [int.from_bytes(emulator.read(memory, 0x02038000 + 4 * i, 4), "little") for i in range(12)]
            assert values == [*before, *written, 0, 0, 0, 1, 1, 1]
        data = save.read_bytes()
        assert len(data) == 0x2000 and data[700 * 8:701 * 8] == bytes.fromhex("1223122212211220")
    finally:
        (root / "port" / "native" / "eeprom.c").unlink()
        with net.store.tx() as db:
            for name, text in kept.items():
                db.execute("UPDATE functions SET status='matched', matched_source=? WHERE name=?", (text, name))


@needs_tools
def test_the_matched_build_still_reads_its_inputs(demo):
    net, _, _ = demo
    proj = net.project_row("game", sync=False)
    inputs = matched_play._inputs(net, proj, net.console(proj))
    assert len(inputs["rows"]) == inputs["total"] and "struct Ball" in inputs["header"]
