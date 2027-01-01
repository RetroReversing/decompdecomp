"""RR64_Decomp's layout (forks/rr64kit.py), on a homemade copy of it."""

import json

import pytest

from decompnet import toolchains
from decompnet.compiler import compile_source
from decompnet.elfobj import extract_function
from decompnet.forks import rr64_unit, rr64kit
from decompnet.forks.project import ForkProject
from decompnet.project import compiler_config


def layout(tmp_path):
    root = tmp_path / "game"
    for rel in ("roadrash64.yaml", "tools/egcs_cc.sh", "tools/lnk2elf.py"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("", encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_listed(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    assert project.needs()["sha1"] == rr64kit.SHA1
    assert project.setup_commands()[-1][0] == "make"
    (root / ".decomp-wtf").mkdir(exist_ok=True)
    (root / rr64kit.PLAN).write_text(json.dumps({"units": [{"name": "src/core/a", "source": "src/core/a.c"}]}),
                                     encoding="utf-8")
    assert rr64kit.write_objdiff(root, log=lambda *_: None)
    unit = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))["units"][0]
    assert unit["base_path"] == "build/src/core/a.o"
    assert unit["target_path"] == ".decomp-wtf/expected/src/core/a.o"


def test_setup_links_the_tools_and_writes_the_rules(tmp_path):
    root = layout(tmp_path)
    installed = []
    tools = tmp_path / "tools"
    assert rr64kit.prepare(root, log=lambda *_: None, install=installed.append, folder=lambda tid: tools / tid)
    assert installed == [tid for _, tid in rr64kit.TOOLS]
    assert (root / rr64kit.LINKS / "egcs").readlink() == tools / "egcs-1.1.0-mips"
    assert "build/%.o: %.c" in (root / "GNUmakefile").read_text(encoding="utf-8")


def test_a_build_that_is_not_the_rom_keeps_the_last_targets(tmp_path, monkeypatch):
    root = layout(tmp_path)
    monkeypatch.chdir(root)
    (root / "src/core").mkdir(parents=True)
    (root / "src/core/a.c").write_text("", encoding="utf-8")
    (root / "build/src/core").mkdir(parents=True)
    obj = root / "build/src/core/a.o"
    obj.write_bytes(b"the ROM's")
    monkeypatch.setattr(rr64_unit, "build_rom", lambda jobs: True)
    rr64_unit.plan(1)
    obj.write_bytes(b"edited")
    monkeypatch.setattr(rr64_unit, "build_rom", lambda jobs: False)
    rr64_unit.plan(1)
    assert (root / rr64_unit.EXPECTED / "src/core/a.o").read_bytes() == b"the ROM's"


def test_the_compiler_is_built_from_the_pinned_source():
    compiler = toolchains.get("egcs-1.1.0-mips")
    assert compiler.kind == "compiler"


def test_rom_projects_can_give_a_function_egcs_110():
    """StarCraft 64 and others had functions only this compiler reproduces: it is a per-function ROM profile."""
    from decompnet.consoles.n64 import N64

    compiler = toolchains.get("egcs-1.1.0-mips")
    profile = next(c for c in N64.compilers if c.id == compiler.id)
    assert not profile.automatic and compiler.family == "gcc" and compiler.platform == "N64"
    assert {"sn-n64-272-0006", "wibo", "psyq-obj-parser"} <= set(compiler.requires)
    assert "{tc:sn-n64-272-0006}/asn64.exe" in compiler.cmd and "-G0" in compiler.flags
    assert N64.up_front_guide(compiler.id) == "gcc-variants"


def test_egcs_110_compiles_to_a_linkable_object(tmp_path):
    tid = "egcs-1.1.0-mips"
    if any(toolchains.installed(t) is None for t in [tid, *toolchains.get(tid).requires]):
        pytest.skip("needs the built EGCS 1.1.0 and SN's assembler (macOS, proprietary pack accepted)")
    cfg = compiler_config(tmp_path, {"compiler": {"toolchain": tid}})
    result = compile_source(cfg, "", 'extern int f(const char*);int probe(void){return f("hi");}')
    assert result.ok, result.log
    assert any(r.symbol == "f" for r in extract_function(result.obj, "probe").relocs)
