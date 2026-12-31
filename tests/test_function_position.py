"""KMC's assembler puts a `nop` before a multiply that starts a file's first function. The game's function had others
before it, so its bytes have none, and compiled alone the right C stayed one instruction off."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from elftools.elf.elffile import ELFFile

from decompnet import toolchains
from decompnet.app.build_copies import strip
from decompnet.compiler import compile_source
from decompnet.elfobj import extract_function
from decompnet.project import compiler_config, place_function

ROOT = Path(__file__).resolve().parent.parent
KMC = "gcc-2.7.2-kmc"
NOP, JR = bytes(4), bytes.fromhex("03e00008")
MUL_S, MULT = bytes.fromhex("460c6002"), bytes.fromhex("00850018")
needs_kmc = pytest.mark.skipif(not toolchains.installed(KMC), reason="needs the pinned KMC GCC")


def test_only_a_target_that_starts_with_a_multiply_says_another_function_came_first():
    kmc = toolchains.get(KMC)
    for word in ("460c6002", "462c6002", "00850018", "00850019", "0085001c", "0085001d"):  # mul.s/d, (d)mult(u)
        assert toolchains.position_prelude(kmc, bytes.fromhex(word) + JR) == kmc.after_function, word
    for code in (NOP + MUL_S, JR, bytes.fromhex("460e6003"), bytes.fromhex("0085001a"), b"", None):  # div.s, div
        assert toolchains.position_prelude(kmc, code) == ""
    assert toolchains.position_prelude(toolchains.get("sn-n64-281"), MUL_S + JR) == ""


def test_the_exported_files_label_is_no_part_of_the_match():
    kmc = toolchains.get(KMC)
    head = toolchains.source_prelude(kmc, "f32 f(f32 a);", MUL_S + JR)
    assert head == kmc.after_function
    assert strip(f'{head}#include "common.h"\n\nint f;\n') == "int f;\n"


@needs_kmc
@pytest.mark.parametrize("level", ["-O1", "-O2", "-O3"])
@pytest.mark.parametrize("source", ["float f(float a, float b) { return a * a * b; }",
                                    "double f(double a, double b) { return a * a * b; }",
                                    "int f(int a, int b) { return a * b; }"])
def test_the_label_gives_the_code_the_function_has_after_another(tmp_path, source, level):
    compiler = {"toolchain": KMC, "flags": ["-G0", "-mips3", "-mgp32", "-mfp32", level]}

    def code(text, target=None):
        cfg = compiler_config(tmp_path, {"compiler": compiler})
        place_function(cfg, compiler, {"target": target})
        built = compile_source(cfg, "", text)
        assert built.ok, built.log
        return extract_function(built.obj, "f").code
    alone, after = code(source), code("void before(void) {}\n" + source)
    assert alone[:4] == NOP and alone.startswith(NOP + after[:8])
    assert code(source, after) == after
    assert code(source, alone) == alone  # a game's function that does start with the nop was its file's first


@pytest.mark.skipif(not (toolchains.installed(KMC) and toolchains.installed("binutils-mips") and shutil.which("ld.lld")
                         and shutil.which("llvm-objcopy")), reason="needs the N64 toolchain, ld.lld and llvm-objcopy")
def test_a_function_starting_with_a_multiply_matches_and_its_export_rebuilds_the_game(tmp_path):
    from decompnet.app.engine import RomNetwork

    for folder in ("demo-rom", "demo-n64", "zlib-n64"):
        shutil.copytree(ROOT / "projects" / folder, tmp_path / folder, ignore=shutil.ignore_patterns("build"))
    source = "float cube_scale(float a, float b) { return a * a * b; }\n"
    with open(tmp_path / "demo-rom" / "src" / "libc.c", "a") as libc:
        libc.write("\n" + source)
    subprocess.run([sys.executable, str(tmp_path / "demo-rom" / "build.py")], check=True)
    build = tmp_path / "demo-rom" / "build"
    with open(build / "demo-quest-64.elf", "rb") as f:
        at = next(s["st_value"] for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
                  if s.name == "cube_scale")

    net = RomNetwork(tmp_path / "app.db", tmp_path)
    slug = net.import_rom(build / "demo-quest-64.z64", confirmed=True, log=lambda *_: None)
    agent, _ = net.local_agent("agent")
    proj = net.project_row(slug)
    row = net.store.one("SELECT name, vram FROM functions WHERE project_id=? AND vram<=? AND vram+size>?",
                        proj["id"], at, at)
    if row["vram"] != at:
        net.split_function(agent, slug, row["name"], f"0x{at:08X}", "cube_scale")
    else:
        net.rename_symbol(agent, slug, row["name"], "cube_scale")
    fn = net.store.one("SELECT * FROM functions WHERE project_id=? AND name='cube_scale'", proj["id"])
    assert fn["target"][:4] == MUL_S
    compiler = net.cfg(proj)["compiler"]
    assert net._judge_with(proj, fn, compiler["toolchain"], compiler["flags"], source)[0]
    assert not net.attempt(agent, "cube_scale", source.replace("a * a * b", "a * b * a"), slug)["matched"]
    assert net.attempt(agent, "cube_scale", source, slug)["matched"]

    out = net.export_rom(slug, log=lambda *_: None)
    assert out["identical"] and out["matched"] == 1 and not out["fallback"]
    tree = Path(out["path"])
    exported = next(f for f in json.loads((tree / "build.json").read_text())["functions"] if f["name"] == "cube_scale")
    text = (tree / exported["c"]).read_text()
    assert text.startswith(toolchains.get(KMC).after_function) and not exported.get("entry_only")
    checked = subprocess.run([sys.executable, "build.py", "check", "cube_scale"], cwd=tree, capture_output=True, text=True)
    assert checked.returncode == 0, checked.stdout + checked.stderr
