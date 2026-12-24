"""Shiftability check (app/shiftability_check.py, rom/export_build.py shift mode, consoles/n64/crc.py)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from decompnet import toolchains
from decompnet.app import shiftability_check
from decompnet.consoles import get as get_console
from decompnet.consoles.n64 import crc as n64_crc
from decompnet.network import NetworkError
from decompnet.rom import export as rom_export


def _load_export_build(tmp_path: Path, build_json: dict):
    (tmp_path / "build.json").write_text(json.dumps(build_json), encoding="utf-8")
    script = tmp_path / "build.py"
    shutil.copyfile(Path(rom_export.__file__).with_name("export_build.py"), script)
    spec = importlib.util.spec_from_file_location("test_shift_export_build", script)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_n64_crc_recomputes_header_checksums():
    # Minimal 0x101000-byte big-endian N64 image with deterministic payload
    image = bytearray(0x101000)
    image[0:4] = b"\x80\x37\x12\x40"
    for off in range(0x1000, 0x1040, 4):
        struct.pack_into(">I", image, off, 0x24020000 + off)
    fixed = n64_crc.fix_checksum(bytes(image))
    c1, c2 = struct.unpack_from(">II", fixed, 0x10)
    assert (c1, c2) != (0, 0)
    assert n64_crc.compute_checksum(fixed) == (c1, c2)
    assert n64_crc.fix_checksum(fixed) == fixed

    # Changing a word inside 0x1000..0x101000 changes the checksum
    mutated = bytearray(fixed)
    struct.pack_into(">I", mutated, 0x1004, 0xDEADBEEF)
    refixed = n64_crc.fix_checksum(bytes(mutated))
    assert refixed[0x10:0x18] != fixed[0x10:0x18]
    assert get_console("n64").fix_rom_checksum(bytes(mutated)) == refixed


def test_parse_shift_spec(tmp_path):
    mod = _load_export_build(tmp_path, {"image": "baserom.z64", "segments": [], "functions": [], "symbols": {}})
    assert mod.parse_shift_spec("text=0x1000,bss=20,rom=0x2000") == {"text": 0x1000, "bss": 32, "rom": 0x2000}
    assert mod.parse_shift_spec("data=0,rodata=16") == {"rodata": 16}
    assert mod.parse_shift_spec("") == {}
    with pytest.raises(ValueError):
        mod.parse_shift_spec("unknown=16")
    with pytest.raises(ValueError):
        mod.parse_shift_spec("text=-16")
    with pytest.raises(ValueError):
        mod.parse_shift_spec("text")


def test_linker_script_shifts_sections_and_tracks_pinned(tmp_path, monkeypatch):
    image = tmp_path / "baserom.z64"
    image.write_bytes(b"\0" * 0x20000)
    (tmp_path / "asm" / "data").mkdir(parents=True)
    (tmp_path / "asm" / "nonmatchings").mkdir(parents=True)
    for rel in ("build/src/fn1.o", "build/asm/data/d1.o", "build/asm/data/b1.o", "build/raw_tail.o"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")

    fake_b = {
        "image": "baserom.z64",
        "segments": [
            {"name": "header", "kind": "raw", "start": 0x0, "end": 0x1000, "objects": ["build/header.o"]},
            {
                "name": "main",
                "kind": "code",
                "start": 0x1000,
                "end": 0x5000,
                "vram": 0x80000400,
                "bss_vram": 0x80004400,
                "bss_size": 0x800,
                "pieces": [{"vram": 0x80002400, "obj": "build/asm/data/d1.o"}],
                "bss": [{"vram": 0x80004400, "obj": "build/asm/data/b1.o"}],
            },
            {"name": "tail", "kind": "raw", "start": 0x5000, "end": 0x6000, "objects": ["build/raw_tail.o"]},
        ],
        "functions": [{"name": "fn1", "vram": 0x80000400, "c": "src/fn1.c", "own": {".rodata": 0x80002400}}],
        "symbols": {"pinned_sym": 0x80001000},
        "assembly": [],
        "data": [],
    }
    mod = _load_export_build(tmp_path, fake_b)
    monkeypatch.setattr(mod, "c_source", lambda fn: fn.get("c"))
    monkeypatch.setattr(mod, "segment_addresses", lambda: {})
    monkeypatch.setattr(mod, "_piece_kind", lambda obj: "data")

    # Skip ELF scanning on empty stub objects by monkeypatching elftools inside linker_script
    class _EmptyElf:
        def __init__(self, _stream):
            pass

        def get_section_by_name(self, _name):
            return None

    import elftools.elf.elffile as elffile_mod
    monkeypatch.setattr(elffile_mod, "ELFFile", _EmptyElf)

    provides = {"fn1": "build/src/fn1.o"}
    placed = [(0x80000400, 0x1000, "build/src/fn1.o")]

    info_text: dict = {}
    ld_text = mod.linker_script(provides, placed, [], shift={"text": 0x1000}, shift_info=info_text)
    assert ". = 0x1000; build/src/fn1.o(.text)" in ld_text
    assert ". = 0x3000; build/asm/data/d1.o(.text .data .rodata .sdata .rdata)" in ld_text
    assert ".main_bss 0x80005400 (NOLOAD)" in ld_text
    assert ".tail 0x6000 : AT(0x6000)" in ld_text
    assert ".own_0 0x80003400 (NOLOAD)" in ld_text
    assert "main_ROM_END = 0x6000;" in ld_text
    assert "main_BSS_START = 0x80005400;" in ld_text
    assert info_text["rom_growth"] == 0x1000
    assert info_text["pinned_count"] == 1
    assert info_text["pinned"][0]["name"] == "pinned_sym"

    # BSS-only shift moves BSS VRAM without growing ROM offsets
    info_bss: dict = {}
    ld_bss = mod.linker_script(provides, placed, [], shift={"bss": 0x1000}, shift_info=info_bss)
    assert ". = 0x0; build/src/fn1.o(.text)" in ld_bss
    assert ".main_bss 0x80005400 (NOLOAD)" in ld_bss
    assert ".tail 0x5000 : AT(0x5000)" in ld_bss
    assert info_bss["rom_growth"] == 0

    # ROM-offset shift leaves main code VRAM/AT untouched and shifts downstream ROM segments
    info_rom: dict = {}
    ld_rom = mod.linker_script(provides, placed, [], shift={"rom": 0x2000}, shift_info=info_rom)
    assert ".main 0x80000400 : AT(0x1000)" in ld_rom
    assert ". = 0x0; build/src/fn1.o(.text)" in ld_rom
    assert ".tail 0x7000 : AT(0x7000)" in ld_rom
    assert "tail_ROM_START = 0x7000;" in ld_rom
    assert info_rom["rom_growth"] == 0x2000
    assert info_rom["rom_segments_shifted"] == 1

    # Bisection shift_after only shifts items at or after the boundary VRAM
    fn2 = tmp_path / "build/src/fn2.o"
    fn2.write_bytes(b"")
    placed2 = [(0x80000400, 0x1000, "build/src/fn1.o"), (0x80000800, 0x1400, "build/src/fn2.o")]
    info_after: dict = {}
    ld_after = mod.linker_script(
        provides, placed2, [], shift={"text": 0x1000}, shift_info=info_after, shift_after=0x80000800
    )
    assert ". = 0x0; build/src/fn1.o(.text)" in ld_after
    assert ". = 0x1400; build/src/fn2.o(.text)" in ld_after
    assert info_after["candidates"] == [0x80000400, 0x80000800]


def test_normalize_sections_and_delta():
    assert shiftability_check.normalize_sections("bss, text, bss, rom, port_data") == ["text", "bss", "rom", "port_data"]
    assert shiftability_check.normalize_sections(None) == ["text", "data", "rodata", "bss", "rom"]
    assert shiftability_check.normalize_delta("0x1004") == 0x1010
    with pytest.raises(NetworkError):
        shiftability_check.normalize_sections("nope")
    with pytest.raises(NetworkError):
        shiftability_check.normalize_delta(8)


def test_classify_probe_outcomes():
    passed = shiftability_check.classify_probe(
        "text", 0x1000, [{"task": 600, "image": 1, "differ_pct": 0.0, "near_pct": 0.0}]
    )
    assert passed["status"] == "passed" and passed["passed"] is True

    differs = shiftability_check.classify_probe(
        "data", 0x1000, [{"task": 600, "image": 1, "differ_pct": 12.5, "near_pct": 5.0, "file": "data_f.png"}]
    )
    assert differs["status"] == "differs" and differs["passed"] is False
    assert differs["differ"] == 1 and differs["differing"][0]["file"] == "data_f.png"

    stalled = shiftability_check.classify_probe(
        "bss", 0x1000, [{"task": 600, "missing": "shifted"}, {"task": 601, "missing": "shifted"}]
    )
    assert stalled["status"] == "stalled" and stalled["passed"] is False

    link_err = shiftability_check.classify_probe("rodata", 0x1000, [], build_error="relocation truncated")
    assert link_err["status"] == "link_failed" and "relocation" in link_err["detail"]


def test_summary_and_image_path(tmp_path: Path):
    assert shiftability_check.summary(tmp_path) is None
    path = shiftability_check.results_file(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({
        "at": 123,
        "settings": {"delta": 4096, "sections": ["text", "bss"], "tasks": 2000, "input": "", "tolerance": 3},
        "probes": [
            {"section": "text", "delta": 4096, "status": "passed", "passed": True, "detail": "ok"},
            {"section": "bss", "delta": 4096, "status": "stalled", "passed": False, "detail": "stalled"},
        ],
    }), encoding="utf-8")
    s = shiftability_check.summary(tmp_path)
    assert s is not None and s["total"] == 2 and s["passed"] == 1 and s["failed"] == 1

    img = shiftability_check.folder(tmp_path) / "text_frame000600.png"
    img.write_bytes(b"png")
    assert shiftability_check.image_path(tmp_path, "text_frame000600.png") == img
    assert shiftability_check.image_path(tmp_path, "../escape.png") is None
    assert shiftability_check.image_path(tmp_path, "bad.txt") is None


def test_fault_resolution_and_bisection():
    errors = ["Core Error: invalid instruction at PC=80002410", "TLB miss at 0x80001420"]
    addrs = shiftability_check.extract_fault_addresses(errors)
    assert addrs == [0x80002410, 0x80001420]

    functions = [(0x80000400, 0x100, "boot_main"), (0x80001400, 0x80, "dma_load")]
    resolved = shiftability_check.resolve_symbol(0x80002410, functions, delta=0x1000)
    assert resolved == {"name": "dma_load", "vram": "0x80001400", "offset": "+0x10", "raw": "0x80002410"}

    stalled = shiftability_check.classify_probe(
        "text", 0x1000, [{"task": 600, "missing": "shifted"}],
        info={"pinned_count": 1, "pinned": [{"name": "dma_load", "address": "0x80001400", "kind": "symbol"}]},
        emulator_info={"vis": 12, "timed_out": False, "errors": errors},
        functions=functions,
    )
    assert stalled["status"] == "stalled"
    assert "dma_load" in stalled["detail"]
    assert stalled["pinned"][0]["is_function"] is True
    assert stalled["emulator"]["faults"][0]["name"] == "dma_load"

    # Binary search finds the exact culprit boundary where shifting at/after it stops failing
    candidates = [0x80000400 + i * 0x100 for i in range(16)]
    culprit = candidates[11]
    found = shiftability_check.bisect_boundary(candidates, lambda v: v > culprit, max_steps=8)
    assert found is not None
    assert found["vram"] == culprit
    assert found["first_safe_vram"] == candidates[12]
    assert found["exact"] is True
    assert found["steps"] <= 5


def test_wasm_port_data_shift_helpers_and_classification():
    from decompnet.port.wasm import build as wasm_build

    assert wasm_build.build_folder() == "build"
    assert wasm_build.build_folder(byte_order=True) == wasm_build.BYTE_ORDER_FOLDER
    assert wasm_build.build_folder(data_shift=0x1000) == wasm_build.SHIFT_FOLDER

    base_flags = wasm_build.link_flags(0)
    assert f"--global-base={wasm_build.DEFAULT_GLOBAL_BASE}" in base_flags
    shifted_flags = wasm_build.link_flags(0x1004)
    assert f"--global-base={wasm_build.DEFAULT_GLOBAL_BASE + 0x1010}" in shifted_flags

    passed = shiftability_check.classify_probe(
        "port_data", 0x1000, [{"task": 600, "image": 1, "differ_pct": 0.0, "near_pct": 0.0}]
    )
    assert passed["status"] == "passed" and passed["passed"] is True
    assert "global-base" in passed["detail"]

    stalled = shiftability_check.classify_probe(
        "port_data", 0x1000, [{"task": 600, "missing": "port"}, {"task": 601, "missing": "port"}]
    )
    assert stalled["status"] == "stalled" and stalled["passed"] is False
    assert "Shifted port build" in stalled["detail"]


# ------------------------------------------------------------------------------------- the console's part, and the GBA's

class _Gba:
    """A console whose emulator is a stand-in: `Console.emulator` as consoles/n64/emulator has it."""

    name = "Game Boy Advance"
    REGIONS = ((0x02000000, 0x40000, 0), (0x03000000, 0x8000, 0x40000))

    def __init__(self, frames):
        self.frames, self.emulator, self.calls = frames, self, []

    def installed(self):
        return Path(".")

    def run(self, rom, vis, *, inputs="", dumps=None, pictures=None, stop=lambda: False):
        ram, frame = self.frames(Path(rom))
        self.calls.append((Path(rom).name, vis, inputs, sorted(dumps)))
        for path in dumps.values():
            path.write_bytes(ram)
        for path in pictures.values():
            path.write_bytes(frame)
        return type("Run", (), {"vis": vis, "timed_out": False, "errors": []})()


def _ram(words: dict[int, int]) -> bytes:
    ram = bytearray(0x48000)
    for address, value in words.items():
        at = address - (0x02000000 if address < 0x03000000 else 0x03000000 - 0x40000)
        struct.pack_into("<I", ram, at, value)
    return bytes(ram)


def _frame(pixel: int = 0x7FFF, dot: int | None = None) -> bytes:
    pixels = [pixel] * (240 * 160)
    if dot is not None:
        pixels[1000] = dot
    return struct.pack(f"<{len(pixels)}H", *pixels)


def test_each_console_brings_its_own_check():
    n64, gba = get_console("n64"), get_console("gba")
    assert n64.shiftability.SECTIONS == shiftability_check.ROM_SECTIONS and n64.shiftability.SUFFIX == ".z64"
    assert gba.shiftability.SECTIONS == ("text", "rodata", "bss") and gba.shiftability.SUFFIX == ".gba"
    # one switch: a console runs the check when it is in its emulator_checks, and the part says how
    assert "shiftability" in n64.emulator_checks and "shiftability" in gba.emulator_checks
    missing = type("No", (), {"emulator": type("E", (), {"installed": lambda s: None})()})()
    assert "install mGBA" in gba.shiftability.missing(missing) and gba.shiftability.missing(_Gba(None)) is None
    frames = gba.shiftability.points(2000)
    assert frames[0] == 60 and frames[-1] == 2000 and len(frames) == 12
    assert gba.shiftability.fault_addresses(["jumped at PC=08001234", "0x03000010 bad"]) == [0x08001234, 0x03000010]
    image = bytearray(0x200)
    image[0xA0:0xA4] = b"TEST"
    fixed = gba.fix_rom_checksum(bytes(image))
    assert fixed[0xBD] == (-(sum(fixed[0xA0:0xBD]) + 0x19)) & 0xFF


def test_gba_ram_is_the_same_when_only_addresses_and_variables_moved():
    part = get_console("gba").shiftability
    regions = _Gba.REGIONS
    text = [(0x08000100, 0x08010000, 0x1000)]
    # a pointer into the code, moved with it; a number that isn't one; a pointer left behind that reads unchanged
    original = _ram({0x02000000: 0x08000201, 0x02000004: 7, 0x03000000: 0x08000300})
    moved = _ram({0x02000000: 0x08001201, 0x02000004: 7, 0x03000000: 0x08000300})
    assert part.ram_differences(original, moved, regions, text) == (0, None)
    wrong = _ram({0x02000000: 0x08001201, 0x02000004: 8, 0x03000000: 0x08000300})
    assert part.ram_differences(original, wrong, regions, text) == (1, 0x02000004)
    # variables moved by the padding are read where they went, and pointers to them may follow
    bss = [(0x02000010, 0x02040000, 0x1000)]
    original = _ram({0x02000000: 0x02000014, 0x02000010: 5, 0x02000014: 9})
    moved = _ram({0x02000000: 0x02001014, 0x02001010: 5, 0x02001014: 9})
    assert part.ram_differences(original, moved, regions, bss) == (0, None)
    stayed = _ram({0x02000000: 0x02000014, 0x02000010: 5, 0x02000014: 9})  # the game still uses the old place
    assert part.ram_differences(original, stayed, regions, bss)[0] == 2
    # a variable linked past EWRAM's 256 KB is seen where the hardware mirrors it, and followed there
    mirror = [(0x02000010, 0x02041000, 0x1000)]
    original = _ram({0x02000100: 0x02040100, 0x02000010: 5})
    moved = _ram({0x02001100: 0x02041100, 0x02001010: 5})
    assert part.ram_differences(original, moved, regions, mirror) == (0, None)


def test_gba_runs_are_compared_by_screen_and_ram(tmp_path):
    original, same, other = tmp_path / "a.gba", tmp_path / "same.gba", tmp_path / "other.gba"
    for path in (original, same, other):
        path.write_bytes(b"rom")
    frames = {"a.gba": (_ram({0x02000000: 1}), _frame()), "same.gba": (_ram({0x02000000: 1}), _frame()),
              "other.gba": (_ram({0x02000000: 2}), _frame(dot=0))}
    console = _Gba(lambda rom: frames[rom.name])
    part = get_console("gba").shiftability
    session = part.Session(console, tmp_path, inputs="30:START", tolerance=0, stop=lambda: False, log=lambda *_: None)
    chosen = [60, 120]
    runs = {}
    for rom in (original, same, other):
        folder = tmp_path / rom.stem
        folder.mkdir()
        info: dict = {}
        runs[rom.stem] = session.run(rom, chosen, folder, info)
        assert info == {"vis": 121, "timed_out": False, "errors": []}
    assert console.calls[0] == ("a.gba", 121, "30:START", chosen)

    out = tmp_path / "out"
    matching = session.compare(runs["a"], runs["same"], chosen, tmp_path, out, prefix="text_", info={})
    probe = shiftability_check.classify_probe("text", 16, matching, info={"moved": 3})
    assert probe["status"] == "passed" and "one flat colour" in probe["detail"]
    pictures = session.compare(runs["a"], runs["other"], chosen, tmp_path, out, prefix="text_", info={})
    probe = shiftability_check.classify_probe("text", 16, pictures, info={"moved": 3})
    assert probe["status"] == "differs" and "2 on screen, 2 in RAM (first at 0x02000000)" in probe["detail"]
    assert probe["differing"][0]["ram_differ"] == 1 and (out / probe["differing"][0]["file"]).is_file()
    # a run that stopped early has no dump for the later frames
    del runs["other"][60], runs["other"][120]
    pictures = session.compare(runs["a"], runs["other"], chosen, tmp_path, out, prefix="", info={})
    assert shiftability_check.classify_probe("text", 16, pictures)["status"] == "stalled"


def test_a_build_where_nothing_moved_or_nothing_was_seen_does_not_pass():
    blank = [{"task": 60, "image": 0, "differ_pct": 0.0, "near_pct": None, "blank": True}]
    nothing = shiftability_check.classify_probe("bss", 16, blank, info={"moved": 0, "note": "no name"})
    assert nothing["status"] == "not_shifted" and not nothing["passed"] and "no name" in nothing["detail"]
    unseen = shiftability_check.classify_probe("text", 16, blank, info={"moved": 3})
    assert unseen["status"] == "inconclusive" and not unseen["passed"]
    ram_only = shiftability_check.classify_probe("text", 16, [{**blank[0], "ram_differ": 4, "ram_at": "0x02000008"}])
    assert ram_only["status"] == "differs" and ram_only["same"] == 0 and ram_only["differ"] == 1


def test_the_n64_check_still_runs_frames_and_compares_graphics_tasks(tmp_path, monkeypatch):
    """check() through the N64's part: every section exported, built with `shift`, checksummed, run for the game's
    frames and drawn beside the original by the port's renderer."""
    import contextlib

    from decompnet.app import analysis_image
    from decompnet.port import frame_compare

    console = get_console("n64")
    rom = tmp_path / "rom.z64"
    rom.write_bytes(b"rom")
    ran, compared, fixed = [], [], []

    def build(cmd, **_):
        assert cmd[2] == "shift"
        Path(cmd[4]).write_bytes(b"shifted")
        Path(cmd[5]).write_text(json.dumps({"pinned_count": 0}))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    def run_console(image, points, inputs, folder, clock="vi", *, stop, run_info=None, **_):
        ran.append((Path(image).name, clock, inputs))
        return {n: folder / f"{n}.bin" for n in points}

    def compare(program, baseline, shifted, points, work, out, *, prefix, tolerance, stop):
        compared.append((program.name, prefix, tolerance))
        return [{"task": points[-1], "image": 1, "differ_pct": 0.0, "near_pct": None}]

    net = type("Net", (), {})()
    net.progress = type("P", (), {"view": staticmethod(contextlib.nullcontext)})()
    net.project_row = lambda slug: {"id": 1, "config": "{}", "root": str(tmp_path)}
    net.console = lambda proj: console
    net.is_rom = lambda proj: True
    monkeypatch.setattr(console.emulator, "installed", lambda: Path("."))
    monkeypatch.setattr(analysis_image, "original_path", lambda proj, cfg: rom)
    monkeypatch.setattr(rom_export, "export_rom", lambda *a, **k: None)
    monkeypatch.setattr(subprocess, "run", build)
    monkeypatch.setattr(type(console), "fix_rom_checksum", lambda self, image: fixed.append(image) or image)
    monkeypatch.setattr(frame_compare, "build", lambda work: work / "renderer")
    monkeypatch.setattr(frame_compare, "run_console", run_console)
    monkeypatch.setattr(frame_compare, "compare_rom_dumps", compare)

    counts = shiftability_check.check(net, "game", tasks=700, inputs=" 300:START ", log=lambda *_: None)
    assert [p["section"] for p in counts["probes"]] == list(shiftability_check.ROM_SECTIONS)
    assert counts["passed"] == 5 and counts["probes"][0]["detail"] == "All 1 pictures match the original ROM."
    assert ran[0] == ("rom.z64", "frames", "300:START") and ran[1] == ("shifted_text.z64", "frames", "300:START")
    assert compared[0] == ("renderer", "text_", 3) and len(fixed) == 5


# ------------------------------------------------------------------------- a homemade cartridge in the real emulator

def _cartridge(tmp_path: Path, *, table: str, variable: str, entry: str) -> Path:
    """An export tree of a tiny homemade program, laid out as the GBA export's: the start-up code calls main through
    `entry`, and main reads a colour through `table` (data after it), keeps it in a RAM variable and draws it through
    `variable`. Each is a name (which moves with what it names) or the address as a number (which stays behind)."""
    from decompnet.consoles.gba import export as gba_export

    header = f""".syntax unified
.text
.arm
_start:
    b start
    .space 0xAE
    .byte 0x96
    .space 0x0A
    .byte 0x51, 0, 0
start:
    ldr r0, to_main
    bx r0
to_main: .4byte {entry}
    .space 4
"""
    main = f""".syntax unified
.text
    .align 2, 0
    .global main
    .thumb
    .thumb_func
    .type main, %function
main:
    ldr r0, display
    movs r1, #4
    lsls r1, r1, #8
    adds r1, #3
    strh r1, [r0]
    ldr r2, from_table
    ldrh r3, [r2]
    ldr r4, keep
    strh r3, [r4]
    ldr r5, take
    ldrh r6, [r5]
    ldr r0, screen
    strh r6, [r0]
loop:
    b loop
    .align 2, 0
display: .4byte 0x04000000
from_table: .4byte {table}
keep: .4byte counter
take: .4byte {variable}
screen: .4byte 0x06000000
    .2byte 0x001F, 0x7C00
"""
    bin_dir = toolchains.path("arm-gnu") / "bin"
    tree = tmp_path / "tree"
    (tree / "asm").mkdir(parents=True)
    (tree / "asm" / "rom_header.s").write_text(header)
    (tree / "asm" / "main.s").write_text(main)
    (tree / "asm" / "pieces.json").write_text(json.dumps([
        {"addr": 0x08000000, "src": "asm/rom_header.s", "name": "rom_header"},
        {"addr": 0x080000D0, "src": "asm/main.s", "name": "main"}]))
    # the original: the same program assembled in one piece, its names at their first addresses
    whole = header + main.replace(".syntax unified\n.text\n", "") + ".set counter, 0x02000000\n.set table, 0x08000100\n"
    (tmp_path / "whole.s").write_text(whole)
    for argv in (["as", "-mcpu=arm7tdmi", "-o", "whole.o", "whole.s"],
                 ["ld", "-Ttext=0x08000000", "-e", "0x08000000", "-o", "whole.elf", "whole.o"],
                 ["objcopy", "-O", "binary", "whole.elf", "tree/baserom.gba"]):
        subprocess.run([str(bin_dir / f"arm-none-eabi-{argv[0]}"), *argv[1:]], cwd=tmp_path, check=True)
    image = (tree / "baserom.gba").read_bytes()
    (tree / "build.json").write_text(json.dumps({
        "platform": "gba", "image": "baserom.gba", "output": "build/game.gba", "base": 0x08000000,
        "sha1": hashlib.sha1(image).hexdigest(), "compiler": {"toolchain": "agbcc", "flags": []},
        "symbols": {"counter": 0x02000000, "table": 0x08000100},
        "functions": [{"name": "main", "addr": 0x080000D0, "size": 0x30, "thumb": True}]}))
    (tree / "build").mkdir()
    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tree / "build.py")
    built = subprocess.run([sys.executable, "build.py"], cwd=tree, capture_output=True, text=True)
    assert built.returncode == 0 and "identical" in built.stdout, built.stdout + built.stderr
    return tree


def _probe_in_the_emulator(tree: Path, section: str, tmp_path: Path) -> dict:
    console = get_console("gba")
    part = console.shiftability
    out, told = tree / "build" / "s.gba", tree / "build" / "s.json"
    subprocess.run([sys.executable, "build.py", "shift", f"{section}=0x1000", str(out), str(told)], cwd=tree,
                   check=True, capture_output=True, text=True)
    info = json.loads(told.read_text())
    session = part.Session(console, tmp_path, inputs="", tolerance=0, stop=lambda: False, log=lambda *_: None)
    runs = []
    for name, rom in (("original", tree / "baserom.gba"), ("shifted", out)):
        (tmp_path / section / name).mkdir(parents=True)
        runs.append(session.run(rom, [5, 30], tmp_path / section / name))
    pictures = session.compare(*runs, [5, 30], tmp_path, tmp_path / section, prefix="", info=info)
    probe = shiftability_check.classify_probe(section, 0x1000, pictures, info=info)
    return {**probe, "pinned": info["pinned"]}


@pytest.mark.skipif(toolchains.installed("arm-gnu") is None or toolchains.installed("mgba") is None,
                    reason="needs arm-gnu and the GBA reference emulator (mgba)")
def test_the_real_emulator_tells_a_name_from_a_pinned_pointer(tmp_path, monkeypatch):
    """Addresses written as names survive each shift; the same one written as a number is caught, in that section."""
    monkeypatch.delenv("DECOMP_EMULATOR", raising=False)  # (tests don't run games; this one runs its own cartridge)
    named = {"entry": "main", "table": "table", "variable": "counter"}
    (tmp_path / "good").mkdir()
    tree = _cartridge(tmp_path / "good", **named)
    for section in ("text", "rodata", "bss"):
        probe = _probe_in_the_emulator(tree, section, tmp_path / "good")
        assert probe["status"] == "passed" and probe["pinned"] == [], (section, probe)
        assert "flat colour" not in probe["detail"], "the screen has the colour drawn on it, so it was compared"
    for section, pinned in (("text", {"entry": "0x080000D1"}), ("rodata", {"table": "0x08000100"}),
                            ("bss", {"variable": "0x02000000"})):
        folder = tmp_path / f"bad_{section}"
        folder.mkdir()
        probe = _probe_in_the_emulator(_cartridge(folder, **{**named, **pinned}), section, folder)
        assert probe["status"] == "differs" and not probe["passed"], (section, probe)
        assert probe["pinned"], section


def test_gba_ram_that_a_moved_address_left_behind_is_told_from_ram_that_is_wrong():
    from types import SimpleNamespace

    from decompnet.consoles.gba import shiftability as part

    moved = [(0x08001000, 0x08400000, 0x1000)]
    at = 0x02000010

    def store(vi, address, value, width):
        return SimpleNamespace(vi=vi, address=address, value=value, width=width)

    def writes(pointer, *later):
        return [store(1, at, pointer, 4), *later]

    def judged(ours, theirs, word, before=10):
        return part.left_by_a_moved_address((at, at, *word), part.last_writes(ours, before),
                                            part.last_writes(theirs, before), moved)

    # a union: a pointer, then a byte and a halfword over it. The second byte is still the pointer's
    ours = writes(0x08377BE0, store(5, at, 0xFF, 1), store(6, at + 2, 0, 2))
    theirs = writes(0x08378BE0, store(5, at, 0xFF, 1), store(6, at + 2, 0, 2))
    assert judged(ours, theirs, (0x00007BFF, 0x00008BFF))
    assert not judged(ours, theirs, (0x00007BFF, 0x00009BFF))  # not what that pointer reads as now
    assert not judged(ours, [store(1, at, 0x08378BE0, 4)], (0x00007BFF, 0x00008BFF), before=1)  # no write yet
    # a number that didn't move, or a later write of the byte, explains nothing
    assert not judged(writes(0x00007B00), writes(0x00008B00), (0x00007B00, 0x00008B00))
    over = writes(0x08377BE0, store(7, at + 1, 0x11, 1))
    assert not judged(over, writes(0x08378BE0, store(7, at + 1, 0x22, 1)), (0x083711E0, 0x083722E0))


def test_gba_code_copied_to_ram_may_differ_as_its_own_rom_does():
    from types import SimpleNamespace

    from decompnet.consoles.gba import shiftability as part

    moved = [(0x08001000, 0x08400000, 0x1000)]
    image, shifted = bytearray(0x2000), bytearray(0x3000)
    image[0x200:0x204], shifted[0x200:0x204] = b"\x01\xf0\x1c\xf8", b"\x01\xf0\x1d\xf8"  # a branch, relinked
    copies = [SimpleNamespace(vi=2, source=0x08000100, destination=0x03000000, bytes=0x1000)]
    at = 0x03000100  # where ROM 0x200 lands
    value, now = (int.from_bytes(data[0x200:0x204], "little") for data in (image, shifted))

    def judged(word, before=10):
        return part.copied_from_what_stayed(word, copies, bytes(image), bytes(shifted), moved, before)

    assert judged((at, at, value, now))
    assert not judged((at, at, value, now + 1))       # not what the shifted game's ROM has
    assert not judged((at, at, value, now), before=2)  # not copied yet
    # bytes from a place that moved are a stale source, whatever they hold
    assert not judged((0x03000F00, 0x03000F00, 0, 0xDEDEDEDE))
