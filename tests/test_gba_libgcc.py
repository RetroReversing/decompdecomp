"""A GBA candidate's `/` and `%` link to the game's own libgcc routines, told by their bytes."""
import hashlib
import importlib.util
import json
import shutil
import subprocess
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from elftools.elf.elffile import ELFFile

from decompnet import consoles, toolchains
from decompnet.app.engine import core
from decompnet.arch import arm
from decompnet.consoles.gba import export as gba_export
from decompnet.consoles.gba import libgcc, sdk_library
from decompnet.rom.symbols import Symbol, SymbolTable

BASE = 0x08000000


def _bl(at: int, dest: int) -> bytes:
    offset = (dest - (at + 4)) >> 1
    return (0xF000 | (offset >> 11) & 0x7FF).to_bytes(2, "little") + (0xF800 | offset & 0x7FF).to_bytes(2, "little")


# a homemade "routine": movs r0, #1; bl <somewhere>; bx lr
HEAD, TAIL = bytes.fromhex("0120"), bytes.fromhex("7047")


def _routine(call: bytes) -> bytes:
    return HEAD + call + TAIL


@pytest.fixture
def homemade(monkeypatch):
    digest = hashlib.sha256(_routine(bytes(4))).hexdigest()
    monkeypatch.setattr(libgcc, "_ROUTINES", (("__divsi3", 8, 2, digest),))


def test_a_routine_is_told_by_its_body_wherever_its_call_goes(homemade):
    for dest in (BASE + 0x100, BASE - 0x100):
        body = _routine(_bl(BASE + 2, dest))
        assert libgcc.identity(body) == libgcc.identity(body + b"\xc0\x46") == "__divsi3"
    body = _routine(_bl(BASE + 2, BASE + 0x100))
    assert libgcc.identity(body[:-2] + bytes.fromhex("0047")) is None  # another return
    assert libgcc.identity(HEAD + bytes(4) + TAIL) is None  # no call where the routine has one
    assert libgcc.identity(body + b"\x70\x47") is None  # more code after it
    assert libgcc.identity(body[:6]) is None


def _net(functions):
    store = SimpleNamespace(one=lambda *_: {"id": 1}, all=lambda *_: functions)
    return SimpleNamespace(project_store=lambda _: store, console=lambda _: consoles.get("gba"))


def test_the_symbol_table_gains_the_compilers_name_and_keeps_its_own(homemade, monkeypatch):
    monkeypatch.setattr(consoles.get("gba").__class__, "support_sizes", (8,))
    body = _routine(_bl(BASE + 2, BASE + 0x100))
    rows = [{"vram": BASE + 0x40, "size": 8, "target": body}]
    table = SymbolTable([Symbol("sub_08000040", BASE + 0x40, 8, "func")])
    core.Core._add_support_names(_net(rows), 1, table)
    assert table.resolve("__divsi3") == BASE + 0x40
    assert table.name_at(BASE + 0x40) == ("sub_08000040", 0)
    assert table.resolve("__modsi3") is None  # not proven: nothing is guessed

    named = SymbolTable([Symbol("__divsi3", BASE + 0x80, 8, "func")])
    core.Core._add_support_names(_net(rows), 1, named)
    assert named.resolve("__divsi3") == BASE + 0x80


def test_a_second_copy_of_a_routine_is_named_by_its_address(homemade, monkeypatch):
    """A ROM holding its program twice has two `__divsi3`; a `/` in the second program calls the second."""
    monkeypatch.setattr(consoles.get("gba").__class__, "support_sizes", (8,))
    body = _routine(_bl(BASE + 2, BASE + 0x100))
    rows = [{"vram": at, "size": 8, "target": body} for at in (BASE + 0x40, BASE + 0x80040)]
    table = SymbolTable([Symbol(f"sub_{row['vram']:08X}", row["vram"], 8, "func") for row in rows])
    core.Core._add_support_names(_net(rows), 1, table)
    assert table.resolve("__divsi3") == BASE + 0x40
    assert arm.second_thunk("__divsi3", BASE + 0x80040, table)
    assert not arm.second_thunk("__modsi3", BASE + 0x80040, table)


def _arm_b(at: int, dest: int, link: bool = False) -> bytes:
    return ((0xEB000000 if link else 0xEA000000) | (dest - (at + 8)) >> 2 & 0xFFFFFF).to_bytes(4, "little")


@pytest.fixture
def homemade_arm(monkeypatch):
    """mov r0, #1; bl <somewhere>; bx lr: an ARM "routine"; and the linker's veneer that leads Thumb code to it."""
    head, tail = bytes.fromhex("0100a0e3"), bytes.fromhex("1eff2fe1")
    monkeypatch.setattr(libgcc, "_ARM_ROUTINES", (("__udivsi3", 12, 4, hashlib.sha256(head + bytes(4) + tail).hexdigest()),))
    monkeypatch.setattr(consoles.get("gba").__class__, "support_sizes", (8, 12))
    return lambda at: head + _arm_b(at + 4, BASE + 0x200, link=True) + tail


def _veneer(at: int, dest: int) -> bytes:
    return bytes.fromhex("7847c046") + _arm_b(at + 4, dest)


def test_an_arm_routines_name_belongs_to_the_veneer_thumb_code_calls(homemade_arm):
    """A GCC 3.0 game's `/` calls `bx pc; nop; b __udivsi3`: the C was right and only its two `bl` rows differed."""
    routine, veneer, other = BASE + 0x40, BASE + 0x80, BASE + 0x90
    rows = [{"vram": routine, "size": 12, "target": homemade_arm(routine)},
            {"vram": veneer, "size": 8, "target": _veneer(veneer, routine)},
            {"vram": other, "size": 8, "target": _veneer(other, BASE + 0x300)}]  # to code nothing proves
    table = SymbolTable([Symbol(f"sub_{row['vram']:08X}", row["vram"], row["size"], "func") for row in rows])
    core.Core._add_support_names(_net(rows), 1, table)
    assert table.resolve("__udivsi3") == veneer
    assert arm.second_thunk("__udivsi3", routine, table)  # an ARM function calls the routine itself
    assert table.name_at(veneer) == ("sub_08000080", 0) and table.name_at(other) == ("sub_08000090", 0)
    assert not arm.second_thunk("__udivsi3", other, table)

    # the routine renamed to its own name keeps it, and a call to the veneer is still the same source
    named = SymbolTable([Symbol("__udivsi3", routine, 12, "func")])
    core.Core._add_support_names(_net(rows), 1, named)
    assert named.resolve("__udivsi3") == routine and arm.second_thunk("__udivsi3", veneer, named)


def test_an_arm_routines_call_names_div0(homemade_arm):
    body = homemade_arm(BASE + 0x40)
    assert libgcc.identity(body) == "__udivsi3" and libgcc.zero_dest(body, BASE + 0x40) == BASE + 0x200
    assert libgcc.identity(body[:-4] + bytes.fromhex("0ef0a0e1")) is None  # another return
    assert libgcc.returns_at_once(bytes.fromhex("1eff2fe1")) and not libgcc.returns_at_once(body[:4])
    assert libgcc.veneer_target(_veneer(BASE, BASE + 0x40)[:-1] + b"\xeb", BASE) is None  # a call, not a jump
    placed = sdk_library.placed([(1, BASE + 0x40, body), (2, BASE + 0x200, bytes.fromhex("1eff2fe1"))], lambda *_: None)
    assert placed[2]["name"] == "__div0"


def test_other_consoles_add_no_names():
    for name in ("ps1", "n64", "ps2"):
        assert consoles.get(name).support_sizes == ()


@pytest.mark.skipif(any(toolchains.installed(t) is None for t in ("gcc-3.0-gba-source", "arm-gnu")),
                    reason="needs gcc-3.0-gba-source, arm-gnu")
@pytest.mark.parametrize("routine", ["udivsi3", "umodsi3", "divsi3", "modsi3"])
def test_gcc_3s_own_libgcc_is_recognised(tmp_path, routine):
    asm = toolchains.require("gcc-3.0-gba-source") / "gcc" / "config" / "arm" / "lib1funcs.asm"
    body = _assemble_file(tmp_path, routine, asm, "-D__THUMB_INTERWORK__")
    assert libgcc.identity(body) == "__" + routine and len(body) in libgcc.SIZES


MISSING = [t for t in ("agbcc", "agbcc-source", "arm-gnu") if toolchains.installed(t) is None]


def _assemble(tmp_path, routine: str, source: str) -> bytes:
    return _assemble_file(tmp_path, routine, toolchains.require("agbcc-source") / "gcc_arm" / "config" / "arm" / f"{source}.asm")


def _assemble_file(tmp_path, routine: str, asm: Path, *flags: str) -> bytes:
    gnu = toolchains.require("arm-gnu") / "bin"
    subprocess.run([str(gnu / "arm-none-eabi-gcc"), "-E", "-x", "assembler-with-cpp", "-nostdinc",
                    "-D__USER_LABEL_PREFIX__=", "-D__ELF__", f"-DL_{routine}", *flags, str(asm), "-o", "r.s"],
                   cwd=tmp_path, check=True, capture_output=True)
    subprocess.run([str(gnu / "arm-none-eabi-as"), "-mcpu=arm7tdmi", "r.s", "-o", "r.o"],
                   cwd=tmp_path, check=True, capture_output=True)
    with open(tmp_path / "r.o", "rb") as f:
        return ELFFile(f).get_section_by_name(".text").data()


@pytest.mark.skipif(bool(MISSING), reason="needs " + ", ".join(MISSING))
@pytest.mark.parametrize("source", ["lib1thumb_981111", "lib1thumb"])
@pytest.mark.parametrize("routine", ["udivsi3", "umodsi3", "divsi3", "modsi3"])
def test_agbccs_own_libgcc_is_recognised(tmp_path, routine, source):
    assert libgcc.identity(_assemble(tmp_path, routine, source)) == "__" + routine


@pytest.mark.skipif(bool(MISSING), reason="needs " + ", ".join(MISSING))
def test_a_candidate_that_divides_matches_the_games_call(tmp_path):
    agbcc, gnu = toolchains.require("agbcc"), toolchains.require("arm-gnu") / "bin"
    (tmp_path / "f.c").write_text("int f(int a, int b) { return a / b; }\n", encoding="utf-8")
    for argv in ([str(gnu / "arm-none-eabi-cpp"), "-nostdinc", "-undef", "f.c", "-o", "f.i"],
                 [str(agbcc / "bin" / "agbcc"), "-mthumb-interwork", "-O2", "f.i", "-o", "f.s"],
                 [str(gnu / "arm-none-eabi-as"), "-mcpu=arm7tdmi", "f.s", "-o", "f.o"]):
        subprocess.run(argv, cwd=tmp_path, check=True, capture_output=True)
    obj = (tmp_path / "f.o").read_bytes()
    elf = ELFFile(BytesIO(obj))
    size = next(s["st_size"] for s in elf.get_section_by_name(".symtab").iter_symbols() if s.name == "f")
    call = next(r["r_offset"] for r in elf.get_section_by_name(".rel.text").iter_relocations()
                if r["r_info_type"] == arm.R_ARM_THM_CALL)
    code = bytearray(elf.get_section_by_name(".text").data()[:size])
    divide = _assemble(tmp_path, "divsi3", "lib1thumb_981111")
    code[call:call + 4] = _bl(BASE + call, BASE + 0x200)
    target = arm.ArmTarget("f", BASE, bytes(code), thumb=True)

    bare = SymbolTable([Symbol("sub_08000200", BASE + 0x200, len(divide), "func")])
    assert not arm.link(obj, "f", target, bare, lambda *_: None).exact
    for body, matches in ((divide, True), (_assemble(tmp_path, "modsi3", "lib1thumb_981111"), False)):
        table = bare.copy()
        core.Core._add_support_names(_net([{"vram": BASE + 0x200, "size": len(body), "target": body}]), 1, table)
        result = arm.link(obj, "f", target, table, lambda *_: None)
        assert result.exact == matches, result.problems


def test_the_export_names_a_thumb_functions_second_name_as_thumb_code(tmp_path):
    """Without its Thumb type, GNU ld takes a `bl __divsi3` for a call into ARM code and adds a veneer."""
    (tmp_path / "build.json").write_text(json.dumps({
        "image": "baserom.gba", "base": BASE, "symbols": {"__divsi3": BASE + 0x40, "D_table": BASE + 0x80},
        "functions": [{"name": "sub_08000040", "addr": BASE + 0x40, "size": 4, "thumb": True}]}))
    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tmp_path / "build.py")
    spec = importlib.util.spec_from_file_location("gba_libgcc_build_under_test", tmp_path / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    (tmp_path / "asm").mkdir()
    (tmp_path / "asm" / "pieces.json").write_text("[]")
    (tmp_path / "baserom.gba").write_bytes(bytes(0x100))
    script, thumb = build.linker_script([], {})
    assert ".thumb_set __divsi3, 0x08000040" in thumb and "__divsi3 =" not in script
    assert "D_table = 0x08000080;" in script


@pytest.mark.skipif(toolchains.installed("arm-gnu") is None, reason="needs arm-gnu")
@pytest.mark.parametrize("plain", ["_call_via_r3", "__divsi3"])
def test_a_call_through_a_pointer_links_to_the_programs_own_copy_of_the_thunk(tmp_path, plain):
    """A ROM that holds its program twice has two `_call_via_r3`: the compiler only writes the plain name, so no C
    could match the second program's calls through a pointer."""
    (tmp_path / "f.s").write_text(".syntax unified\n.text\n.thumb\n.thumb_func\n.global f\n.type f, %function\nf:\n"
                                  "    push {lr}\n    bl " + plain + "\n    pop {r0}\n    bx r0\n.size f, .-f\n")
    gnu = toolchains.require("arm-gnu") / "bin"
    subprocess.run([str(gnu / "arm-none-eabi-as"), "-mcpu=arm7tdmi", "-o", "f.o", "f.s"], cwd=tmp_path, check=True)
    first, second, other = BASE + 0x100, BASE + 0x200, BASE + 0x300
    copy = f"{plain}_{second:08X}"
    names = {plain: first, copy: second, f"_call_via_r4_{other:08X}": other}

    def code(dest):
        return bytes.fromhex("00b5") + _bl(BASE + 2, dest) + bytes.fromhex("01bc0047")

    table = SymbolTable([Symbol(name, at, 4, "func") for name, at in names.items()])
    for dest, matches in ((first, True), (second, True), (other, False), (second + 4, False)):
        result = arm.link((tmp_path / "f.o").read_bytes(), "f", arm.ArmTarget("f", BASE, code(dest)), table,
                          lambda *_: None)
        assert result.exact == matches, (hex(dest), result.problems)

    # the export's linker takes the object's name as it is: the object must ask for the copy
    functions = [{"name": n, "addr": at, "size": 4, "thumb": True} for n, at in names.items()]
    me = {"name": "f", "addr": BASE, "size": 10, "thumb": True}
    (tmp_path / "build.json").write_text(json.dumps({"image": "baserom.gba", "base": BASE, "symbols": {},
                                                     "functions": [me, *functions]}))
    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tmp_path / "build.py")
    spec = importlib.util.spec_from_file_location("gba_thunk_build_under_test", tmp_path / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    for dest, wanted in ((first, plain), (second, copy)):
        (tmp_path / "baserom.gba").write_bytes(code(dest))
        shutil.copyfile(tmp_path / "f.o", tmp_path / "g.o")
        build.call_own_thunks("g.o", me)
        assert build._undefined("g.o") == {wanted}


def test_a_routine_that_calls_nothing_is_told_by_its_whole_body(monkeypatch):
    """libgcc2.c's __muldi3 has no `bl`: a draft never gets its 64-bit types back, so it is SDK code by its bytes."""
    body = bytes.fromhex("f0b5f0bdffff0000")
    monkeypatch.setattr(libgcc, "_ROUTINES", (("__muldi3", 8, None, hashlib.sha256(body).hexdigest()),))
    assert libgcc.identity(body) == "__muldi3" and libgcc.zero_call(body) is None
    assert libgcc.identity(body[:-1] + b"\x01") is None
