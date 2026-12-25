"""`mipspro-7.2.1-ncc`: MIPSpro 7.2.1's C++ front end (a locally built native companion) over IDO 7.1's back end."""
import capstone
import pytest

from decompnet import toolchains
from decompnet.compiler import compile_source
from decompnet.consoles.n64 import N64
from decompnet.consoles.n64.mipspro721_ncc import options
from decompnet.elfobj import extract_function
from decompnet.project import compiler_config

ID = "mipspro-7.2.1-ncc"

# A homemade switch with four dense cases: IDO's own front ends compare and branch, 7.2.1's makes a table.
SOURCE = """
extern "C" {
extern int out[];
void probe(int which)
{
    switch (which) {
    case 0: out[0] = 7; break;
    case 1: out[3] = 1; break;
    case 2: out[5] = 2; break;
    case 3: out[9] = 4; break;
    }
}
}
"""


def test_it_is_a_per_function_profile_that_needs_the_native_companion(tmp_path, monkeypatch):
    tc = toolchains.get(ID)
    compiler = next(c for c in N64.compilers if c.id == ID)
    assert not compiler.automatic
    assert (tc.source_extension, tc.requires, tc.runtime_from) == ("cpp", ["ido-7.1"], "mipspro-7.2.1-cxx")
    assert {p for part in tc.parts for p in part["platforms"]} == {"macos-arm64"}
    monkeypatch.setattr(toolchains, "data_dir", lambda: tmp_path)
    assert toolchains.installed(ID) is None
    with pytest.raises(toolchains.ToolchainError, match="does not download"):
        toolchains.require(ID)


def test_ido_flags_reach_the_right_phases():
    front, level, isa, small, assembler = options(
        ["-O1", "-mips2", "-G", "0", "-non_shared", "-Xcpluscomm", "-Wab,-r4300_mul", "-woff", "649", "-DNDEBUG"])
    assert (front, level, isa, small, assembler) == (["-DNDEBUG"], "-O1", "2", "0", ["-r4300_mul"] * 2)
    with pytest.raises(ValueError, match="-framepointer"):
        options(["-framepointer"])


def test_four_cases_make_a_jump_table(tmp_path):
    if toolchains.installed(ID) is None or toolchains.installed("ido-7.1") is None:
        pytest.skip("needs IDO 7.1, the MIPSpro 7.2.1 front end and its native companion")
    cfg = compiler_config(tmp_path, {"compiler": {"toolchain": ID}})
    result = compile_source(cfg, "", SOURCE)
    assert result.ok, result.log
    code = extract_function(result.obj, "probe").code
    mips = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_BIG_ENDIAN)
    jumps = {i.op_str for i in mips.disasm(code, 0) if i.mnemonic == "jr"}
    assert jumps - {"$ra"}  # the table's jump through a register, beside the returns
