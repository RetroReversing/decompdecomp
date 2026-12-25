"""`mipspro-7.2.1-ncc`: MIPSpro 7.2.1's C++ front end (a locally built native companion) over IDO 7.1's back end,
and `mipspro-7.2.1-ido5.3-ncc`, the same front end over IDO 5.3's."""
import capstone
import pytest

from decompnet import toolchains
from decompnet.compiler import compile_source
from decompnet.consoles.n64 import N64
from decompnet.consoles.n64.mipspro721_ncc import options
from decompnet.elfobj import extract_function
from decompnet.project import compiler_config

ID = "mipspro-7.2.1-ncc"
OLD_BACK_END = "mipspro-7.2.1-ido5.3-ncc"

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


@pytest.mark.parametrize("ident, back_end", [(ID, "ido-7.1"), (OLD_BACK_END, "ido-5.3")])
def test_it_is_a_per_function_profile_that_needs_the_native_companion(tmp_path, monkeypatch, ident, back_end):
    tc = toolchains.get(ident)
    compiler = next(c for c in N64.compilers if c.id == ident)
    assert not compiler.automatic
    assert f"{{tc:{back_end}}}" in tc.cmd
    assert (tc.source_extension, tc.requires, tc.runtime_from) == ("cpp", [back_end], "mipspro-7.2.1-cxx")
    assert {p for part in tc.parts for p in part["platforms"]} == {"macos-arm64"}
    monkeypatch.setattr(toolchains, "data_dir", lambda: tmp_path)
    assert toolchains.installed(ident) is None
    with pytest.raises(toolchains.ToolchainError, match="does not download"):
        toolchains.require(ident)


def test_ido_flags_reach_the_right_phases():
    front, level, isa, small, assembler = options(
        ["-O1", "-mips2", "-G", "0", "-non_shared", "-Xcpluscomm", "-Wab,-r4300_mul", "-woff", "649", "-DNDEBUG"])
    assert (front, level, isa, small, assembler) == (["-DNDEBUG"], "-O1", "2", "0", ["-r4300_mul"] * 2)
    with pytest.raises(ValueError, match="-framepointer"):
        options(["-framepointer"])


# A record copied whole: IDO 5.3's back end moves it through $at, IDO 7.1's through a temporary.
COPY = """
extern "C" {
struct Table { float level[7]; };
extern Table source;
void take(Table *);
void probe(void) { Table copy = source; take(&copy); }
}
"""


def _instructions(tmp_path, ident, source):
    cfg = compiler_config(tmp_path, {"compiler": {"toolchain": ident}})
    result = compile_source(cfg, "", source)
    assert result.ok, result.log
    code = extract_function(result.obj, "probe").code
    return list(capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 | capstone.CS_MODE_BIG_ENDIAN).disasm(code, 0))


@pytest.mark.parametrize("ident, back_end", [(ID, "ido-7.1"), (OLD_BACK_END, "ido-5.3")])
def test_four_cases_make_a_jump_table_and_the_back_end_shows_in_a_block_copy(tmp_path, ident, back_end):
    if toolchains.installed(ident) is None or toolchains.installed(back_end) is None:
        pytest.skip("needs IDO, the MIPSpro 7.2.1 front end and its native companion")
    jumps = {i.op_str for i in _instructions(tmp_path, ident, SOURCE) if i.mnemonic == "jr"}
    assert jumps - {"$ra"}  # the table's jump through a register, beside the returns
    loads = {i.op_str.split(",")[0] for i in _instructions(tmp_path, ident, COPY) if i.mnemonic == "lw"}
    assert ("$at" in loads) == (back_end == "ido-5.3")
