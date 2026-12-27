"""Which words of a GBA ROM the export writes as names (consoles/gba/pointers.py), and the shifted build that
follows (export_build.py): a word only becomes a name when the code is seen using it as an address."""

from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from decompnet import toolchains
from decompnet.app.engine import RomNetwork
from decompnet.consoles.gba import pointers

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "projects" / "demo-gba-play"
BASE = 0x08000000
MISSING = [tool for tool in ("agbcc", "arm-gnu", "luvdis") if toolchains.installed(tool) is None]


def _rom() -> tuple[bytes, list[tuple[int, int, bool]]]:
    """A ROM assembled by hand: one function that reads through a pointer and stores a number that only looks like
    one, one that calls through a table, and data that holds look-alikes."""
    rom = bytearray(0x400)

    def at(address: int, *halves: int) -> None:
        struct.pack_into(f"<{len(halves)}H", rom, address, *halves)

    def word(address: int, value: int) -> None:
        struct.pack_into("<I", rom, address, value)

    word(0x000, 0xEA00002E)  # b 0xC0
    word(0x0C0, 0xE12FFF1E)  # bx lr
    # ldr r0,=data; ldr r1,[r0]; ldr r2,=0x08000302; ldr r3,=variable; str r2,[r3]; bx lr
    at(0x100, 0x4803, 0x6801, 0x4A03, 0x4B04, 0x601A, 0x4770, 0x46C0, 0x46C0)
    word(0x110, BASE + 0x300)
    word(0x114, BASE + 0x302)  # a packed constant: only ever stored
    word(0x118, 0x02000010)
    # lsls r0,#2; ldr r1,=table; adds r0,r0,r1; ldr r0,[r0]; bx r0
    at(0x120, 0x0080, 0x4903, 0x1840, 0x6800, 0x4700, 0x46C0, 0x46C0, 0x46C0)
    word(0x130, BASE + 0x200)
    at(0x140, 0x4770)
    for i, value in enumerate((BASE + 0x141, BASE + 0x101, BASE + 0x100)):  # the table, then something else
        word(0x200 + 4 * i, value)
    word(0x320, BASE + 0x101)  # graphics that happen to spell a function's address, which no code points at
    word(0x324, BASE + 0x120)
    return bytes(rom), [(BASE + 0x100, 0x1C, True), (BASE + 0x120, 0x14, True), (BASE + 0x140, 2, True)]


def test_a_word_is_an_address_only_when_the_code_uses_it_as_one():
    image, functions = _rom()
    proof = pointers.analyze(image, functions)
    assert {a - BASE for a in proof.words} == {
        0x110,  # read through
        0x118,  # written through
        0x130, 0x200, 0x204,  # the table, and its entries: they are called
    }
    # the look-alike stays a number, and says why; the graphics are not addresses however they read
    assert {a - BASE for a in proof.loaded} == {0x114}
    assert not proof.ends and not proof.fixed_ram


def test_a_fact_found_two_calls_down_reaches_the_first_caller_in_a_later_pass():
    """Functions run again only when what they call has learnt something: the pool word is passed through two calls to
    the function that reads through it, and each caller is read before its callee."""
    rom = bytearray(0x400)

    def at(address: int, *halves: int) -> None:
        struct.pack_into(f"<{len(halves)}H", rom, address, *halves)

    def bl(address: int, target: int) -> tuple[int, int]:
        off = target - address - 4
        return 0xF000 | (off >> 12) & 0x7FF, 0xF800 | (off >> 1) & 0x7FF

    struct.pack_into("<I", rom, 0, 0xEA00002E)
    at(0x100, 0x4802, *bl(0x102, 0x120), 0x4770)  # ldr r0,=data; bl middle; bx lr
    struct.pack_into("<I", rom, 0x10C, BASE + 0x300)
    at(0x120, *bl(0x120, 0x140), 0x4770)  # bl leaf; bx lr
    at(0x140, 0x6801, 0x4770)  # ldr r1,[r0]; bx lr
    functions = [(BASE + 0x100, 0x10, True), (BASE + 0x120, 6, True), (BASE + 0x140, 4, True)]
    assert BASE + 0x10C in pointers.analyze(bytes(rom), functions).words


def test_what_a_recursive_function_stores_stops_growing():
    """A tree walk that keeps its argument in a RAM variable and calls itself on both children: each pass said its
    stores again one pointer deeper, twice as many every time, so an import held gigabytes and didn't end."""
    rom = bytearray(0x400)

    def bl(address: int, target: int) -> tuple[int, int]:
        off = target - address - 4
        return 0xF000 | (off >> 12) & 0x7FF, 0xF800 | (off >> 1) & 0x7FF

    # push {r4,lr}; adds r4,r0,#0; ldr r1,=variable; str r0,[r1]; ldr r0,[r0]; bl self; ldr r0,[r4,#4]; bl self; pop
    code = (0xB510, 0x1C04, 0x4904, 0x6008, 0x6800, *bl(0x10A, 0x100), 0x6860, *bl(0x110, 0x100), 0xBD10)
    struct.pack_into(f"<{len(code)}H", rom, 0x100, *code)
    struct.pack_into("<I", rom, 0x118, 0x02000010)
    analysis = pointers._Analysis(bytes(rom), [(BASE + 0x100, 0x1C, True)])
    walk = analysis.functions[BASE + 0x100]
    sizes = []
    for _ in range(8):
        analysis.run(walk)
        sizes.append(len(walk.stores))
    assert (0x02000010, (("param", 0), 0, 0)) in walk.stores  # the argument itself
    assert max(pointers._depth(value) for _, value in walk.stores) == pointers._DEPTH  # and its children's children
    assert sizes[-1] == sizes[-2] == sizes[-3]


def test_a_copy_found_after_a_lookup_is_used_by_the_next_one():
    rom = bytearray(0x400)
    for address, value in ((0x100, BASE + 0x200), (0x104, 0x02000000), (0x108, 0x02000010)):
        struct.pack_into("<I", rom, address, value)
    analysis = pointers._Analysis(bytes(rom), [])
    assert analysis.rom_of(0x02000004) == 0x02000004
    analysis.copies.add((BASE + 0x100, BASE + 0x104))
    assert analysis.rom_of(0x02000004) == 0x02000004  # the loop's end isn't known yet
    analysis.pairs.add((BASE + 0x104, BASE + 0x108))
    assert analysis.rom_of(0x02000004) == BASE + 0x204 and analysis.rom_of(0x02000010) == 0x02000010


def test_padding_never_parts_code_from_what_it_reaches_by_distance():
    image, functions = _rom()
    glued = pointers.analyze(image, functions).glued

    def can_part(address):
        return not any(low < address <= high for low, high in glued)

    assert not can_part(BASE + 0x102) and not can_part(BASE + 0x110)  # a fall-through, a literal-pool load
    assert can_part(BASE + 0x120) and can_part(BASE + 0x140)


def _build_module(folder: Path, build: dict):
    shutil.copyfile(ROOT / "src" / "decompnet" / "consoles" / "gba" / "export_build.py", folder / "build.py")
    (folder / "build.json").write_text(json.dumps(build), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("gba_build_under_test", folder / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_build_writes_proven_words_as_names_and_leaves_the_rest(tmp_path):
    image, functions = _rom()
    proof = pointers.analyze(image, functions)
    build = _build_module(tmp_path, {
        "base": BASE, "symbols": {"g_flag": 0x02000010}, "pointers": sorted(proof.words), "ends": [],
        "functions": [{"name": f"f_{a - BASE:X}", "addr": a, "size": n, "thumb": t} for a, n, t in functions]})
    names = build.pointer_names(image)
    assert names[BASE + 0x118] == "g_flag" and names[BASE + 0x200] == "f_140" and names[BASE + 0x130] == "D_08000200"
    text = build.words_asm(image, BASE + 0x110, BASE + 0x11C, names)
    assert ".4byte D_08000300" in text and ".4byte g_flag" in text
    assert ".byte 2, 3, 0, 8" in text and "08000302" not in text


@pytest.mark.skipif(toolchains.installed("arm-gnu") is None, reason="needs arm-gnu")
def test_a_pool_word_the_disassembly_wrote_as_bytes_or_instructions_becomes_a_name(tmp_path):
    image, _ = _rom()
    build = _build_module(tmp_path, {"base": BASE, "symbols": {}, "functions": []})
    piece = tmp_path / "piece.s"
    # as luvdis leaves code it didn't follow: byte rows, and a pool read as instructions
    rows = ", ".join(str(b) for b in image[0x100:0x110])
    piece.write_text(f".syntax unified\n.text\n.thumb\n_08000100:\n    .byte {rows}\n"
                     "    lsls r0, r0, #0x0C\n    lsrs r0, r0, #0x00\n_08000114:\n    .4byte 0x08000302\n",
                     encoding="utf-8")
    build.symbolize(piece, BASE + 0x100, BASE + 0x118, image, {BASE + 0x110: "D_08000300"})
    text = piece.read_text()
    assert ".4byte D_08000300" in text and ".4byte 0x08000302" in text and "lsls" not in text
    assert "_08000114:" in text


@pytest.fixture(scope="module")
def play(tmp_path_factory):
    if MISSING:
        pytest.skip("needs " + ", ".join(MISSING))
    folder = tmp_path_factory.mktemp("pointers")
    subprocess.run([sys.executable, str(PLAY / "build.py"), str(folder / "demo")], check=True, capture_output=True,
                   timeout=600)
    net = RomNetwork(folder / "app.db", folder)
    slug = net.import_rom(folder / "demo" / "demobounce.gba", confirmed=True, log=lambda *_: None)
    result = net.export_rom(slug, log=lambda *_: None)
    return net, slug, result, (folder / "demo" / "demobounce.gba").read_bytes()


def test_the_demos_addresses_move_with_their_code(play):
    net, slug, result, original = play
    assert result["identical"], result.get("log")
    tree = Path(result["path"])
    build = json.loads((tree / "build.json").read_text())

    def word(address):
        return struct.unpack_from("<I", original, address - BASE)[0]

    proven = {word(a) for a in build["pointers"]}
    by_name = {f["addr"] for f in build["functions"]}
    assert {0x03007FFC, 0x02000000} <= proven and len(proven & {a | 1 for a in by_name}) >= 4  # the callbacks
    out, told = tree / "build" / "s.gba", tree / "build" / "s.json"
    subprocess.run([sys.executable, "build.py", "shift", "rodata=0x1000", str(out), str(told)], cwd=tree, check=True,
                   capture_output=True, timeout=600)
    info, image = json.loads(told.read_text()), out.read_bytes()
    assert info["moved"] and not info["pinned"], info["pinned"]
    start = info["moved_ranges"][0][0]
    moved = [a for a in build["pointers"] if a < start and start <= word(a) < BASE + len(original)]
    assert moved and all(struct.unpack_from("<I", image, a - BASE)[0] == word(a) + 0x1000 for a in moved)


@pytest.mark.skipif(toolchains.installed("mgba") is None, reason="needs the reference emulator (mGBA)")
def test_the_shifted_demo_runs_like_the_original(play, monkeypatch):
    from decompnet.app import shiftability_check

    net, slug, _, _ = play
    monkeypatch.delenv("DECOMP_EMULATOR", raising=False)
    probes = {p["section"]: p for p in shiftability_check.check(net, slug, tasks=700, log=lambda *_: None)["probes"]}
    assert probes["rodata"]["status"] == "passed", probes["rodata"]
    assert probes["bss"]["status"] == "passed", probes["bss"]
    # the screen is the same with the code moved; the one word of RAM that differs is the game's own checksum of
    # structs that hold function pointers
    text = probes["text"]
    assert not text["missing"] and not text["pinned_count"], text
    assert all(r["differ_pct"] == 0 and r["ram_differ"] == 1 for r in text["differing"]), text["differing"]


def test_the_words_beside_a_proven_pointer_are_addresses_when_they_name_something_known():
    rom = bytearray(0x400)

    def word(address: int, value: int) -> None:
        struct.pack_into("<I", rom, address, value)

    functions = [(BASE + 0x100, 0x20, True), (BASE + 0x120, 0x10, True)]
    # a table of records: an enter, a leave nothing has called yet, the next record, and a fill
    for at, value in ((0x200, BASE + 0x101), (0x204, BASE + 0x121), (0x208, BASE + 0x300), (0x20C, 0x08080808),
                      (0x210, BASE + 0x101)):
        word(at, value)
    word(0x380, BASE + 0x121)  # a function's address on its own, far from any pointer: graphics can spell that
    word(0x1FC, BASE + 0x99)   # beside one, but naming nothing
    word(0x110, BASE + 0x121)  # in a function's own code: the code's proofs speak for it
    found = pointers.kin(bytes(rom), functions, {BASE + 0x200, BASE + 0x2F0} | {BASE + 0x208})
    # 0x204 is a listed function; 0x208 was proven already; 0x20C is a fill, so the row stops there
    assert found == {BASE + 0x204}
    word(0x20C, BASE + 0x300)  # what the proven word beside it holds too: the same record again
    assert pointers.kin(bytes(rom), functions, {BASE + 0x200, BASE + 0x208}) == {BASE + 0x204, BASE + 0x20C,
                                                                              BASE + 0x210}


@pytest.fixture(scope="module")
def tables(tmp_path_factory):
    """Demo Bounce with records that hold pointers and are only reached through a pointer a struct holds, exported
    without and with the game watched."""
    if missing := MISSING + (["mgba"] if toolchains.installed("mgba") is None else []):
        pytest.skip("needs " + ", ".join(missing))
    folder = tmp_path_factory.mktemp("tables")
    subprocess.run([sys.executable, str(PLAY / "build.py"), str(folder / "demo"), "--tables"], check=True,
                   capture_output=True, timeout=600)
    net = RomNetwork(folder / "app.db", folder)
    rom = folder / "demo" / "demobounce.gba"
    slug = net.import_rom(rom, confirmed=True, log=lambda *_: None)
    return net, slug, rom


def _export(net, slug) -> tuple[Path, dict]:
    result = net.export_rom(slug, log=lambda *_: None)
    assert result["identical"], result.get("log")
    tree = Path(result["path"])
    return tree, json.loads((tree / "build.json").read_text())


def _shift(tree: Path, section: str) -> tuple[Path, dict]:
    out, told = tree / "build" / f"{section}.gba", tree / "build" / f"{section}.json"
    subprocess.run([sys.executable, "build.py", "shift", f"{section}=0x1000", str(out), str(told)], cwd=tree,
                   check=True, capture_output=True, timeout=600)
    return out, json.loads(told.read_text())


def test_words_only_a_run_shows_are_left_behind_and_named_first_offender_first(tables, monkeypatch, tmp_path):
    from decompnet import consoles
    from decompnet.app import shiftability_check

    net, slug, rom = tables
    monkeypatch.setenv("DECOMP_EMULATOR", "0")  # only what the code itself shows
    tree, build = _export(net, slug)
    shifted, info = _shift(tree, "rodata")
    assert not build["watched"] and info["pinned_count"] >= 3, info["pinned"]
    monkeypatch.delenv("DECOMP_EMULATOR")
    console = consoles.get("gba")
    session = console.shiftability.Session(console, tmp_path, inputs="", tolerance=3, stop=lambda: False,
                                           log=lambda *_: None)
    functions = [(f["addr"], f["size"], f["name"]) for f in build["functions"]]
    first = session.offenders(shifted, rom, info, 120, functions)
    frames = [int(p["kind"].split(" at frame ")[1].split(":")[0]) for p in first]
    # (the built ROM has no symbols: the function that read it goes by its address)
    names = {f["name"] for f in build["functions"]}
    assert frames == sorted(frames) and first[0]["name"] in names, first
    assert shiftability_check.annotate_pinned(first, names)[0]["is_function"]


def test_watching_the_game_names_them_and_leaves_numbers_that_are_not_used(tables, monkeypatch):
    net, slug, rom = tables
    monkeypatch.delenv("DECOMP_EMULATOR", raising=False)
    tree, build = _export(net, slug)
    image = rom.read_bytes()
    values = {struct.unpack_from("<I", image, a - BASE)[0] for a in build["pointers"]}
    # the pictures, their records and the scene: named once the game has read through them
    assert len(build["watched"]) >= 3
    assert not values & {BASE + 0x400, BASE + 0x404}, "a number the game only adds up became an address"
    look_alikes = {"0x08000400", "0x08000404"}
    for section in ("rodata", "text"):
        _, info = _shift(tree, section)
        # (those two read as places in the code that moved, so they are listed; nothing else is left)
        assert {p["address"] for p in info["pinned"]} <= look_alikes, (section, info["pinned"])
