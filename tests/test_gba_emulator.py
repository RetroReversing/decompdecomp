"""The GBA reference emulator (consoles/gba/emulator): its pinned source, the frontend's report, a run against a
stand-in program, which checks the console gets, and real runs of a homemade ROM (tests/gba_probe) where mGBA and
arm-gnu are installed (CI has neither)."""
import stat
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from decompnet import arch, consoles, toolchains
from decompnet.app import tools
from decompnet.consoles.gba import emulator
from decompnet.network import NetworkError
from decompnet.port import playthrough

GBA = consoles.get("gba")
PROBE = Path(__file__).parent / "gba_probe" / "probe.s"


def test_the_emulator_is_pinned_and_built_from_source():
    tc = toolchains.get("mgba")
    assert tc.build == "mgba" and "cmake" in tc.requires and tc.binary_name == "mgba-frontend" and tc.license == "MPL-2.0"
    assert all(len(p["sha256"]) == 64 and p["file"].startswith("mgba-") for p in tc.parts)
    assert (emulator.HERE / "frontend.c").is_file()
    assert GBA.emulator is emulator and ("mgba" in [pack for pack, _ in GBA.packs])


def test_addresses_are_folded_as_the_hardware_mirrors_them():
    assert emulator.offset_of(0x02000010) == 0x10 == emulator.offset_of(0x02040010)
    assert emulator.offset_of(0x03007FFF) == 0x47FFF == emulator.offset_of(0x03FFFFFF)
    assert emulator.offset_of(0x06018000) == emulator.offset_of(0x06010000)
    assert emulator.offset_of(0x08000000) is None
    dump = bytes(0x40000) + b"\x01\x02\x03\x04" + bytes(emulator.DUMP_SIZE - 0x40004)
    assert emulator.read(dump, 0x03000000, 4) == b"\x01\x02\x03\x04"
    assert emulator.read(dump, 0x0203FFFE, 4) == b""  # runs out of its region
    assert emulator.address_of(0x40000) == 0x03000000


def test_pictures_make_a_png_sheet():
    red = struct.pack("<H", 0x1F) * (240 * 160)
    sheet = emulator.png([red, red, red], cols=2)
    assert sheet[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", sheet[16:24]) == (480, 320)


@pytest.fixture
def stand_in(tmp_path, monkeypatch):
    """A frontend that writes what it was asked into its report, so the Python side runs without mGBA."""
    folder = tmp_path / "mgba"
    folder.mkdir()
    program = folder / emulator.FRONTEND
    program.write_text(f"""#!{sys.executable}
import os, sys, time
e = os.environ
(open(e["SEEN"], "w")).write(repr({{k: v for k, v in e.items() if k.startswith("EMU_") and k != "EMU_BREAK_FILE"}}))
if "EMU_BREAK_FILE" in e:
    print("break 3 0800072c 080003ab 1 2 3 4 1 1 0 0 0 5 6 7 8 0")
print("watch 1 08000104 0 9 0 0 0 9 0 1 02000100 cafef00d 0 0 0 0 4")
print("cut short 1 2")
for item in e.get("EMU_DUMP", "").split(chr(10)):
    if item:
        vi, path = item.split(":", 1)
        open(path, "wb").write(b"x")
        print("dumped", vi, path)
print("frame 60", flush=True)
if e.get("HANG"):
    time.sleep(60)
if e.get("FAIL"):
    print("error could not load the ROM")
    sys.exit(3)
print("stopped", e["EMU_VIS"])
""")
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(emulator, "installed", lambda: folder)
    monkeypatch.setattr(emulator, "current", lambda f, log=None: f)
    monkeypatch.setenv("SEEN", str(tmp_path / "seen"))
    rom = tmp_path / "my game.gba"
    rom.write_bytes(b"rom")
    return rom


def _seen(tmp_path) -> dict:
    return eval((tmp_path / "seen").read_text())  # noqa: S307 - the stand-in's own repr


def test_a_run_asks_the_frontend_and_reads_its_report(stand_in, tmp_path):
    got = emulator.run(stand_in, 90, inputs="10:a, 20:", dumps={90: tmp_path / "d.bin"}, breaks=[0x800072C],
                       watches=[(0x2000100, 4)], saves=tmp_path / "saves", patches={0x3000000: 5},
                       writes=[(4, 0x2000000, 2, 7)], first_only=True, scenes=[30], report_from=2,
                       expansion_pak=True, controller_pak=True)
    seen = _seen(tmp_path)
    assert seen["EMU_INPUT"] == "10:A,20:" and seen["EMU_WATCH"] == "2000100:4" and seen["EMU_FROM"] == "2"
    assert seen["EMU_SAVE"].endswith("saves/my game.sav") and seen["EMU_WRITES"] == "4:2000000:2:7"
    assert seen["EMU_PATCH"] == "3000000:5" and seen["EMU_FIRST"] == "1" and seen["EMU_SCENES"] == "30"
    call, write = got.hits
    assert (call.kind, call.vi, call.pc, call.ra, call.args, call.words, call.thumb) == (
        "break", 3, 0x800072C, 0x80003AB, (1, 2, 3, 4), (5, 6, 7, 8), True)
    assert (write.kind, write.via, write.address, write.value) == ("watch", "dma", 0x2000100, 0xCAFEF00D)
    assert got.vis == 90 and got.dumps[90].read_bytes() == b"x" and not got.timed_out


def test_a_run_cut_short_keeps_what_it_said_and_a_failed_one_says_why(stand_in, monkeypatch):
    monkeypatch.setenv("HANG", "1")
    got = emulator.run(stand_in, 1000, timeout=1)
    assert got.timed_out and got.vis == 60
    with pytest.raises(emulator.EmulatorError, match="Stopped"):
        emulator.run(stand_in, 1000, stop=lambda: True)
    monkeypatch.delenv("HANG")
    monkeypatch.setenv("FAIL", "1")
    with pytest.raises(emulator.EmulatorError, match="could not load the ROM"):
        emulator.run(stand_in, 5)


@pytest.mark.parametrize("asked", [{"frame_dumps": {1: Path("x")}},
                                   {"input_clock": "frames"}])
def test_what_only_the_n64_emulator_does_is_refused(stand_in, asked):
    with pytest.raises(emulator.EmulatorError, match="can't do this yet"):
        emulator.run(stand_in, 5, **asked)


def test_only_what_works_on_the_console_is_offered():
    assert GBA.emulator_checks == {"behaviour", "call_hints", "pictures", "state", "sound", "shiftability"}
    n64 = consoles.get("n64")
    assert n64.emulator_checks == {"behaviour", "call_hints", "pictures", "state", "sound", "shiftability"}
    for name in ("watch_in_emulator", "get_function_trace", "compare_behaviour", "get_call_hints"):
        assert tools._supports(GBA, name, False) and tools._supports(n64, name, False)
    assert not tools._supports(GBA, "compare_candidate_behaviour", False)
    assert tools._supports(n64, "compare_candidate_behaviour", False)


def test_scripts_take_the_consoles_buttons():
    pad = type("Pad", (), {"buttons": frozenset(emulator.BUTTONS), "sticks": False})()
    assert playthrough._normalize_inputs("10:a+select,20:", pad) == "10:A+SELECT,20:"
    for wrong in ("10:Z", "10:SX=20"):
        with pytest.raises(NetworkError, match="Valid buttons: A, B, DOWN"):
            playthrough._normalize_inputs(wrong, pad)
    with pytest.raises(NetworkError, match="Unknown button `SELECT`"):
        playthrough._normalize_inputs("10:SELECT")  # the N64's pad has none


def test_memory_reads_are_little_endian_at_the_dumps_own_offsets():
    dump = bytearray(emulator.DUMP_SIZE)
    struct.pack_into("<I", dump, 0x40000 + 0x10, 1234)
    assert playthrough.read_ram_value(dump, 0x03000010, "u32", big_endian=False, offset_of=emulator.offset_of) == 1234
    assert playthrough.read_ram_value(dump, 0x08000000, "u32", offset_of=emulator.offset_of) is None


# --- real runs ------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    missing = [t for t in ("mgba", "arm-gnu") if toolchains.installed(t) is None]
    if missing:
        pytest.skip("needs " + ", ".join(missing))
    work = tmp_path_factory.mktemp("probe")
    bin_dir = Path(toolchains.path("arm-gnu")) / "bin"
    for argv in (["as", "-mcpu=arm7tdmi", "-o", work / "probe.o", PROBE],
                 ["ld", "-Ttext=0x08000000", "-o", work / "probe.elf", work / "probe.o"],
                 ["objcopy", "-O", "binary", work / "probe.elf", work / "probe.gba"]):
        subprocess.run([bin_dir / f"arm-none-eabi-{argv[0]}", *map(str, argv[1:])], check=True, timeout=120)
    return work / "probe.gba"


def test_a_real_run_is_repeatable_and_sees_buttons_saves_and_writes(probe, tmp_path, monkeypatch):
    monkeypatch.delenv("DECOMP_EMULATOR", raising=False)

    def once(name, **kw):
        got = emulator.run(probe, 5, dumps={5: tmp_path / f"{name}.bin"}, pictures={5: tmp_path / f"{name}.raw"}, **kw)
        assert got.vis == 5 and not got.errors
        return (tmp_path / f"{name}.bin").read_bytes(), (tmp_path / f"{name}.raw").read_bytes()

    first, again, held = once("a"), once("b"), once("c", inputs="0:A")
    assert first == again and len(first[0]) == emulator.DUMP_SIZE and len(first[1]) == 76800
    assert first[1][:2] == b"\x1f\x00" and held[1][:2] == b"\xe0\x03"  # red, then green with A held

    def boots(dump):
        return struct.unpack("<I", emulator.read(dump, 0x02000000, 4))[0]

    saves = tmp_path / "saves"
    assert [boots(once("s", saves=saves)[0]) for _ in range(3)] == [1, 2, 3] and boots(once("t")[0]) == 1

    got = emulator.run(probe, 3, watches=[(0x02000000, 4), (0x02000100, 4), (0x02000200, 4)])
    assert [(h.via, h.address, h.value) for h in got.hits] == [
        ("cpu", 0x02000000, 1), ("dma", 0x02000100, 0xCAFEF00D), ("bios", 0x02000200, 0xCAFEF00D)]
    got = emulator.run(probe, 3, breaks=[0x08000120], max_hits=3)  # the loop: ARM, a hit each time round
    assert [(h.pc, h.thumb) for h in got.hits] == [(0x08000120, False)] * 3


def test_what_a_hit_says_and_stores_is_arms():
    arm = arch.get("arm").debugger
    symbols = type("S", (), {"label": lambda self, a: f"f@{a:08X}"})()
    call = emulator.Hit("break", 1, 0x8000578, 0x800075F, (1, 2, 3, 4), 1, (0, 0, 0, 0))
    assert arm.call_text(symbols, call).startswith("called from f@0800075A (returns to 0800075E, Thumb caller); r0-r3")

    def stores(word, size, thumb=True, via="cpu"):
        hit = emulator.Hit("watch", 1, 0x8000000, 0, (0, 0, 0, 0), 0, thumb=thumb, via=via)
        return arm.store_type(lambda a, n: word.to_bytes(n, "little"), hit, False)

    assert stores(0x6008, 2) == (4, "u32") and stores(0x7008, 2) == (1, "u8") and stores(0x8008, 2) == (2, "u16")
    assert stores(0xE5810000, 4, thumb=False) == (4, "u32") and stores(0xE1C100B0, 4, thumb=False) == (2, "u16")
    assert stores(0x6808, 2) is None and stores(0x6008, 2, via="dma") is None  # a load; a DMA write
