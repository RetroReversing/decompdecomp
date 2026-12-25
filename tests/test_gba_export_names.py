"""How a Game Boy Advance export's build tells Thumb code from data where the project only has a name for it, and what
its progress report compares (consoles/gba/export_build.py), on homemade games."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from decompnet import toolchains
from decompnet.consoles.gba import export as gba_export
from tests.test_gba import _gba_build

BASE = 0x08000000
needs_arm = pytest.mark.skipif(toolchains.installed("arm-gnu") is None, reason="needs the Arm GNU toolchain")
needs_objdiff = pytest.mark.skipif(toolchains.installed("objdiff-cli") is None, reason="needs objdiff-cli")
HEAD = ".syntax unified\n.text\n.thumb\n"

# `helper` and `idle` are code that no listed function starts at; `label` is a string at an odd address
GAME = """
    .thumb_func
caller:
    push {lr}
    bl helper
    ldr r0, 1f
    ldr r1, 2f
    pop {pc}
    .align 2, 0
1:  .4byte idle
2:  .4byte label
    .thumb_func
helper:
    movs r0, #1
    bx lr
    .thumb_func
idle:
    bx lr
    .align 2, 0
    .thumb_func
last:
    movs r0, #2
    bx lr
    .byte 0
label: .ascii "PLAY\\0"
    .align 2, 0
"""
CALLER = """
    .global caller
    .thumb_func
    .type caller, %function
caller:
    push {lr}
    bl helper
    ldr r0, 1f
    ldr r1, 2f
    pop {pc}
    .align 2, 0
1:  .4byte idle
2:  .4byte label
    .size caller, . - caller
"""


def homemade(tmp_path, original: str, c: dict[str, str], listed: dict[str, int], names: dict[str, int] | None = None):
    """A build of a homemade game: `original` is its code, `c` the objects its C functions compile to (as assembly),
    `listed` the functions the project knows (name: size) and the symbols are every other label of `original`, `names`
    over them. What nothing covers is the original's bytes, as in a real export."""
    module = _gba_build(tmp_path, {"image": "baserom.gba", "output": "build/game.gba", "base": BASE, "symbols": {},
                                   "functions": []})
    module.setup = lambda: None
    for folder in ("asm", "build/src", "src"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)

    def assemble(text, obj):
        (tmp_path / "build" / "in.s").write_text(HEAD + text)
        module.run([module.arm("as"), *module.AS_FLAGS, "-o", obj, "build/in.s"])

    assemble(original, "build/original.o")
    module.run([module.arm("ld"), "-Ttext", hex(BASE), "-e", hex(BASE), "-o", "build/original.elf", "build/original.o"])
    module.run([module.arm("objcopy"), "-O", "binary", "build/original.elf", "baserom.gba"])
    from elftools.elf.elffile import ELFFile

    with open(tmp_path / "build" / "original.elf", "rb") as f:
        found = {s.name: (s["st_value"], s["st_info"]["type"]) for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
                 if s.name and s.name[0] != "$" and s["st_shndx"] == 1 and s["st_info"]["type"] != "STT_SECTION"}
    code = {n for n, (_, kind) in found.items() if kind == "STT_FUNC"}
    module.B["functions"] = [
        {"name": n, "seg": "game", "addr": found[n][0] & ~1, "size": size, "thumb": bool(found[n][0] & 1),
         **({"c": f"src/{n}.c"} if n in c else {})} for n, size in listed.items()]
    module.B["symbols"] = {n: at & ~1 if n in code else at for n, (at, _) in found.items() if n not in listed} | (names or {})
    objs = {}
    for name, text in c.items():
        (tmp_path / "src" / f"{name}.c").write_text("")
        os.utime(tmp_path / "src" / f"{name}.c", (1, 1))
        objs[name] = f"build/src/{name}.o"
        assemble(text, objs[name])
    (tmp_path / "asm" / "pieces.json").write_text("[]")
    module.assembled_pieces, module.own_config = module.build_objects, lambda fn, configs: None

    def compiled():  # (in place of compiling: the objects above, with what the build does to each one)
        for fn in module.B["functions"]:
            if fn["name"] in objs:
                module.keep_even_pointers(objs[fn["name"]], fn)
        return [], dict(objs)

    module.build_objects = compiled
    return module


@needs_arm
def test_a_name_for_thumb_code_no_function_starts_at_is_thumb_code(tmp_path, capsys):
    """A call to it got a veneer that ran into whatever came next (the linker blamed a function that was right), and a
    pointer to it lost its Thumb bit. A string at an odd address stays where it is."""
    game = homemade(tmp_path, GAME, {"caller": CALLER}, {"caller": 20, "last": 4})
    assert game.build()
    assert game.thumb_names({"caller": "build/src/caller.o"}, (tmp_path / "baserom.gba").read_bytes()) == ({"helper", "idle"}, [])
    assert "note:" not in capsys.readouterr().out
    script = (tmp_path / "build" / "game.ld").read_text()
    assert f"label = 0x{game.B['symbols']['label']:08X};" in script and game.B["symbols"]["label"] & 1


@needs_arm
def test_an_automatic_data_name_that_c_calls_is_thumb_code(tmp_path):
    """C drafted before a function was known calls it by a data name, `D_08004D18()`; the project never lists it."""
    game = homemade(tmp_path, GAME, {"caller": CALLER.replace("helper", "D_08000014")}, {"caller": 20, "last": 4},
                    {"idle": 0x08000018, "label": 0x08000021})
    assert game.build()


@needs_arm
def test_a_byte_after_a_name_is_not_taken_for_thumb_code(tmp_path, capsys):
    """The judge lets a pointer differ from its name by the Thumb bit, so C may name a table where the game points at
    its second byte. Its bytes aren't code: the build doesn't guess, and says what it saw."""
    original = GAME.replace("idle\n2:", "table + 1\n2:") + "table: .4byte 0xFFFFFFFF, 0xFFFFFFFF\n    .thumb_func\nend:\n    bx lr\n    .align 2, 0\n"
    game = homemade(tmp_path, original, {"caller": CALLER.replace("idle", "table")}, {"caller": 20, "last": 4, "end": 2})
    assert not game.build()
    out = capsys.readouterr().out
    assert "note: table (0x" in out and "don't read as Thumb code" in out and "in caller" in out


@needs_arm
def test_evidence_that_a_name_is_two_things_stops_the_build(tmp_path):
    original = GAME.replace("idle\n2:", "0x08000014\n2:")  # (its plain address, beside a call to it)
    game = homemade(tmp_path, original, {"caller": CALLER.replace("idle", "helper")}, {"caller": 20, "last": 4})
    with pytest.raises(SystemExit, match=r"helper \(0x\w+\) can't be linked as one thing: a Thumb call reaches it at "
                                         r"0x08000002 in caller; a pointer is its plain address at 0x0800000C in caller"):
        game.build()


@needs_arm
def test_a_second_name_for_a_function_may_be_where_its_bytes_start(tmp_path):
    """A game copies the code before a function to RAM and names the function's start as the end: its plain address.
    C may use a second name for that, or the listed function's own declared as data (`runIwramCode`)."""
    original = GAME.replace("idle\n2:", "0x0800001C\n2:") + "    .set ends, 0x0800001C\n"
    for name in ("ends", "last"):
        (tmp_path / name).mkdir()
        game = homemade(tmp_path / name, original, {"caller": CALLER.replace("idle", name)}, {"caller": 20, "last": 4},
                        {"ends": 0x0800001C})
        assert game.build(), name


@needs_arm
def test_arm_code_behind_the_games_own_veneer_is_not_thumb_code(tmp_path, capsys):
    """The original's call lands on a veneer: a name for the ARM code behind it mustn't become Thumb code. With the
    veneer named, the call links, and an ARM function's pointer keeps no Thumb bit."""
    original = """
    .thumb_func
caller:
    push {lr}
    bl veneer
    ldr r0, 1f
    pop {pc}
    .align 2, 0
1:  .4byte far
    .thumb_func
veneer:
    bx pc
    nop
    .arm
    b far
    .thumb
    .thumb_func
last:
    bx lr
    .align 2, 0
    .arm
    .type far, %function
far:
    bx lr
"""
    c = "    .global caller\n    .thumb_func\n    .type caller, %function\n" + original[original.index("caller:"):original.index("    .thumb_func\nveneer")] + "    .size caller, . - caller\n"
    (tmp_path / "a").mkdir()
    game = homemade(tmp_path / "a", original, {"caller": c}, {"caller": 16, "last": 2})
    assert game.build() and "note:" not in capsys.readouterr().out
    (tmp_path / "b").mkdir()
    game = homemade(tmp_path / "b", original, {"caller": c.replace("bl veneer", "bl far")}, {"caller": 16, "last": 2})
    image = (tmp_path / "b" / "baserom.gba").read_bytes()
    thumb, notes = game.thumb_names({"caller": "build/src/caller.o"}, image)
    assert not thumb and len(notes) == 1 and "far (0x" in notes[0] and "veneer at 0x08000010" in notes[0]


# ---- the progress report ----

def test_a_pool_word_past_the_end_leaves_no_symbol_there(tmp_path):
    """objdiff refuses an object with a symbol past its section's end, and with it the whole report."""
    if toolchains.installed("arm-gnu") is None:
        pytest.skip("needs the Arm GNU toolchain")
    from elftools.elf.elffile import ELFFile

    module = _gba_build(tmp_path, {"image": "baserom.gba", "base": BASE, "symbols": {}, "functions": []})
    # (the second as `asm/` holds it once the first build wrote it, or an older one did)
    for label in ("_08000040", ".Lpool_08000040", "pool_08000040"):
        body = module.far_pool_loads(f"f:\n    ldr r0, {label} @ =0x03000A24\n    bx lr\n", BASE, {"f": BASE})
        (tmp_path / "f.s").write_text(HEAD + body)
        module.run([module.arm("as"), *module.AS_FLAGS, "-o", "f.o", "f.s"])
        with open(tmp_path / "f.o", "rb") as f:
            elf = ELFFile(f)
            text = elf.get_section_by_name(".text")
            assert text.data()[:4] == bytes.fromhex("0f487047"), label
            assert all(s["st_value"] <= text["sh_size"] for s in elf.get_section_by_name(".symtab").iter_symbols())


SPELLED = """
    .thumb_func
f:
    push {lr}
    ldr r0, 1f
    ldr r1, 2f
    ldr r2, 3f
    bl helper
    pop {pc}
    .align 2, 0
1:  .4byte 0x03000A24
2:  .4byte helper
3:  .4byte inner
inner:
    movs r0, #0
    bx lr
    .thumb_func
helper:
    bx lr
    .align 2, 0
"""


def _report(tmp_path, game) -> dict[str, float]:
    game.targets()
    (tmp_path / "objdiff.json").write_text(gba_export.objdiff_json(game.B["functions"]))
    run = subprocess.run([str(toolchains.binary("objdiff-cli")), "report", "generate", "-o", "build/report.json"],
                         cwd=tmp_path, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    report = json.loads((tmp_path / "build" / "report.json").read_text())
    return {fn["name"]: fn.get("fuzzy_match_percent", 0.0) for unit in report["units"] for fn in unit["functions"]}


@needs_arm
@needs_objdiff
def test_c_that_links_to_the_games_bytes_is_reported_as_matched(tmp_path, monkeypatch, capsys):
    """The disassembly names a RAM variable, a switch's case or a call its own way: 227 of a game's 1,051 functions were
    reported as unmatched in a build that was identical. A function that differs still is."""
    piece = SPELLED.replace("0x03000A24", "gCounter").replace("3:  .4byte inner", "3:  .4byte _0800001C").replace("bl helper", "bl _08000020")
    c = "    .global f\n    .type f, %function\n" + SPELLED[:SPELLED.index("    .thumb_func\nhelper")] + "    .size f, . - f\n"
    results = {}
    for what, text in {"same": c, "constant": c.replace("0x03000A24", "0x03000A28"), "name": c.replace("2:  .4byte helper", "2:  .4byte other"),
                       "instruction": c.replace("movs r0, #0", "movs r0, #1")}.items():
        root = tmp_path / what
        root.mkdir()
        game = homemade(root, SPELLED, {"f": text}, {"f": 32, "helper": 2}, {"gCounter": 0x03000A24, "other": 0x03000A30})
        slices = {"f": ("asm/f.s", piece[:piece.index("    .thumb_func\nhelper")].replace("f:", ".global f\nf:"), BASE)}
        monkeypatch.setattr(game, "function_slices", lambda slices=slices: slices)
        (root / "asm" / "macros.inc").write_text("")
        results[what] = _report(root, game)["f"]
        assert (f"{int(what == 'same')} of 1 functions built from C link to the original's bytes") in capsys.readouterr().out
    assert results.pop("same") == 100.0
    assert all(score < 100.0 for score in results.values()), results


@needs_arm
def test_a_function_the_disassembly_cut_short_is_compared_by_its_bytes(tmp_path, monkeypatch):
    """Its symbol would reach past its object, which objdiff refuses along with the whole report."""
    from elftools.elf.elffile import ELFFile

    game = homemade(tmp_path, SPELLED, {}, {"f": 32, "helper": 2})
    (tmp_path / "asm" / "macros.inc").write_text("")
    monkeypatch.setattr(game, "function_slices", lambda: {"f": ("asm/f.s", ".thumb_func\n.global f\nf:\n    push {lr}\n", BASE)})
    game.targets()
    with open(tmp_path / "build" / "asm" / "fn" / "f.o", "rb") as f:
        assert ELFFile(f).get_section_by_name(".text").data() == (tmp_path / "baserom.gba").read_bytes()[:32]


@needs_arm
@needs_objdiff
@pytest.mark.parametrize("defined", ["f", "sub_08000000"])
def test_c_that_refers_to_something_else_is_not_reported_as_matched(tmp_path, monkeypatch, capsys, defined):
    """objdiff's report doesn't compare what a word refers to. The game has an address two bytes into a function here,
    and the C, which names it, links to another word: it said matched, in a build that said "differs". The C may still
    define the function under the name it had before: objdiff compared nothing then, and said matched."""
    original = "    .thumb_func\nf:\n    ldr r0, 1f\n    bx lr\n1:  .4byte 0x0800000A\n    .thumb_func\nhelper:\n    bx lr\n    .align 2, 0\n"
    c = "    .global f\n    .thumb_func\n    .type f, %function\nf:\n    ldr r0, 1f\n    bx lr\n1:  .4byte helper\n    .size f, . - f\n"
    older = re.sub(r"\bf\b", defined, c)
    game = homemade(tmp_path, original, {"f": older}, {"f": 8, "helper": 2})
    (tmp_path / "asm" / "macros.inc").write_text("")
    monkeypatch.setattr(game, "function_slices", lambda: {"f": ("asm/f.s", c.replace("    .size f, . - f\n", ""), BASE)})
    game.listed_name("build/src/f.o", game.B["functions"][0])  # (as build_objects does)
    assert not game.build()
    assert _report(tmp_path, game)["f"] < 100.0
    assert "note: f isn't the original's code: the word at 0x08000004 is 0x0800000A, and helper gives 0x08000009" in capsys.readouterr().out


@needs_arm
def test_c_that_calls_a_renamed_function_by_its_older_name_still_links(tmp_path):
    original = GAME.replace("idle\n2:", "last\n2:")
    last = "    .global older\n    .thumb_func\n    .type older, %function\nolder:\n    movs r0, #2\n    bx lr\n    .size older, . - older\n"
    game = homemade(tmp_path, original, {"caller": CALLER.replace("idle", "older"), "last": last}, {"caller": 20, "last": 4})
    game.listed_name("build/src/last.o", game.B["functions"][1])
    assert game._globals("build/src/last.o") == {"last"}
    assert game.build()


def test_inline_assembly_has_a_category_of_its_own():
    functions = [{"seg": "game", "name": n, "addr": BASE, "c": f"src/{n}.c", **more}
                 for n, more in (("plain", {}), ("special", {"inline_asm": True}))]
    config = json.loads(gba_export.objdiff_json(functions))
    assert config["progress_categories"] == [{"id": "inline_asm", "name": "Inline assembly"}]
    assert [u["metadata"].get("progress_categories") for u in config["units"]] == [None, ["inline_asm"]]
    assert "progress_categories" not in json.loads(gba_export.objdiff_json(functions[:1]))


def test_a_cmp_with_pc_that_the_assembler_refuses_is_written_as_its_halfword(tmp_path):
    """Data luvdis reads as code holds `cmp pc, r7`, which stopped a whole game's rebuild."""
    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tmp_path / "build.py")
    (tmp_path / "build.json").write_text("{}")
    spec = importlib.util.spec_from_file_location("gba_cmp_build_under_test", tmp_path / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)

    body = "_08030980:\n\tcmp pc, r7\n\tcmp r7, pc @ note\n_1: cmp sp, pc\n\tcmp r1, r2\n\tmov r1, pc\n"
    assert build.unassemblable(body) == ("_08030980:\n\t.2byte 0x45BF\n\t.2byte 0x457F @ note\n_1: .2byte 0x45FD\n"
                                   "\tcmp r1, r2\n\tmov r1, pc\n")


def test_luvdis_reads_a_32_mib_cartridges_second_half_where_it_is():
    """With 24-bit offsets the second half of the assembly was a copy of the first, and no export of it rebuilt."""
    from decompnet.consoles.gba.luvdis_run import whole_rom

    source = "addr = item & 0xffffff\nstop &= 0xffffff\n"
    scope = {"item": 0x09000010, "stop": 0x2000000}
    scope["self"] = type("Flags", (), {"size": 0x2000000})()
    exec(whole_rom(source), scope)
    assert scope["addr"] == 0x1000010 and scope["stop"] == 0x2000000


def test_luvdis_writes_a_bx_the_assembler_would_change_as_its_halfword():
    from decompnet.consoles.gba import luvdis_run

    for value, expected in ((0x4750, "bx r10"), (0x4754, ".2byte 0x4754"), (0x47D0, ".2byte 0x47D0")):
        scope = {"value": value, "ins": "bx r10"}
        exec(luvdis_run.patched(luvdis_run.BX), scope)
        assert scope["emit"] == expected


def test_a_start_luvdis_names_like_a_listed_function_gets_another_name(tmp_path):
    """A function whose start moved keeps its old address as its name, which luvdis also gives what is left there."""
    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tmp_path / "build.py")
    (tmp_path / "build.json").write_text(json.dumps({"functions": [
        {"name": "sub_0801E12A", "addr": 0x0801E12C}, {"name": "sub_0801E160", "addr": 0x0801E160}]}))
    spec = importlib.util.spec_from_file_location("gba_clash_build_under_test", tmp_path / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)

    once = "\tthumb_func_start sub_0801E12A\n\tthumb_func_start sub_0801E160\n"
    assert build.clashing_names(once) == ()
    twice = "\tnon_word_aligned_thumb_func_start sub_0801E12A\n" + once
    assert build.clashing_names(twice) == ("thumb_func 0x801E12A unlisted_0801E12A",)


@needs_arm
def test_an_object_with_more_functions_keeps_only_the_one_it_is_for(tmp_path):
    """A restored C file holding its neighbours too linked them twice. The kept one still reaches the others, and its
    own literal pool, by name."""
    from elftools.elf.elffile import ELFFile

    from decompnet.elfobj import _function_symbols

    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tmp_path / "build.py")
    (tmp_path / "build.json").write_text("{}")
    spec = importlib.util.spec_from_file_location("gba_keep_build_under_test", tmp_path / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    one = "\t.align 2\n\t.global {0}\n\t.thumb_func\n\t.type {0}, %function\n{0}:\n{1}\t.size {0}, .-{0}\n"
    (tmp_path / "f.s").write_text(
        HEAD + one.format("other", "\tbx lr\n\tnop\n")
        + one.format("mine", "\tbl other\n\tldr r0, 1f\n\tbx lr\n\t.align 2\n1:\t.word 2f\n2:\tbx lr\n\t.align 2\n"))
    tool = toolchains.ensure("arm-gnu", log=lambda *_: None) / "bin"
    subprocess.run([str(tool / "arm-none-eabi-as"), "-mcpu=arm7tdmi", "-o", "f.o", "f.s"], cwd=tmp_path, check=True)

    build.keep_only(tmp_path / "f.o", "mine")

    with open(tmp_path / "f.o", "rb") as f:
        elf = ELFFile(f)
        assert list(_function_symbols(elf)) == ["mine"]
        assert elf.get_section_by_name(".symtab").get_symbol_by_name("other")[0]["st_shndx"] == "SHN_UNDEF"
    subprocess.run([str(tool / "arm-none-eabi-ld"), "-Ttext=0x08000000", "--defsym", "other=0x08000100", "-e", "0",
                    "-o", "f.elf", "f.o"], cwd=tmp_path, check=True)
    subprocess.run([str(tool / "arm-none-eabi-objcopy"), "-O", "binary", "-j", ".text", "f.elf", "f.bin"],
                   cwd=tmp_path, check=True)
    code = (tmp_path / "f.bin").read_bytes()
    assert int.from_bytes(code[8:12], "little") == 0x0800000C  # the word points at the label behind it
