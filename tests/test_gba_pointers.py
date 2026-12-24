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
