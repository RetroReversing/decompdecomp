"""`ido-5.3-ncc`: IDO 7.1's C++ driver and front end over IDO 5.3's back end, a per-function N64 profile whose folder
is put together from the two installed compilers (toolchains.Toolchain.mix)."""
import json
import shutil

import capstone
import pytest

from decompnet import toolchains
from decompnet.compiler import compile_source
from decompnet.consoles.n64 import N64
from decompnet.elfobj import extract_function
from decompnet.project import compiler_config

BACK_END = ("uopt", "ugen", "as1")
SEVEN = ("NCC", "cc", "cfe", "edgcpfe", "acpp", "err.english.cc", *BACK_END)
FIVE = ("cc", "cfe", "acpp", "libc.so", *BACK_END)

# A homemade 16-byte struct assigned whole. IDO 5.3's code generator copies it a word at a time through $at;
# IDO 7.1's uses a $t register and never $at.
SOURCE = """
struct Block { int a; int b; int c; int d; };
extern "C" void probe(Block *to, Block *from)
{
    *to = *from;
}
"""


def _fake(home, tid, names, accepted=True):
    """A parent's install as toolchains.installed() accepts it: its files (each naming where it came from) and a
    manifest with the entry's fingerprint."""
    folder = home / tid
    folder.mkdir(parents=True)
    for name in names:
        (folder / name).write_text(f"{tid}:{name}")
    manifest = {"id": tid, "parts": [], "license_accepted": accepted, "installed_at": 1.0,
                "fingerprint": toolchains.fingerprint(toolchains.get(tid))}
    (folder / toolchains.MANIFEST).write_text(json.dumps(manifest))
    return folder


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    home = tmp_path / "toolchains"
    home.mkdir()
    monkeypatch.setenv("DECOMPNET_TOOLCHAINS", str(home))
    return home


def test_the_profile_is_listed_beside_ncc_and_runs_its_driver():
    ncc, mixed = toolchains.get("ido-7.1-ncc"), toolchains.get("ido-5.3-ncc")
    compiler = next(c for c in N64.compilers if c.id == "ido-5.3-ncc")
    assert not compiler.automatic  # per function, by a trial: never in the routine comparisons
    assert (mixed.platform, mixed.arch, mixed.source_extension) == ("N64", "mips", "cpp")
    assert mixed.cc == ncc.cc == ["{tc}/NCC", "-c"] and mixed.flags == ncc.flags
    assert mixed.flags == ["-O2", "-mips2", "-G", "0", "-non_shared", "-Xcpluscomm", "-Wab,-r4300_mul", "-woff",
                           "649,838,712"]
    assert mixed.mix == {"base": "ido-7.1", "take": {"ido-5.3": list(BACK_END)}}
    assert mixed.requires == ["ido-7.1", "ido-5.3"] and not mixed.runtime_from
    assert mixed.proprietary and not mixed.own_copy
    assert mixed.supported == toolchains.get("ido-7.1").supported
    assert toolchains.path("ido-5.3-ncc").name == "ido-5.3-ncc"  # a folder of its own, not IDO 7.1's


def test_it_is_there_only_when_both_parents_are(scratch):
    assert toolchains.installed("ido-5.3-ncc") is None
    _fake(scratch, "ido-7.1", SEVEN)
    assert toolchains.installed("ido-5.3-ncc") is None  # IDO 7.1 alone: no back end to take
    with pytest.raises(toolchains.ToolchainError, match="not installed"):
        toolchains.require("ido-5.3-ncc")
    assert not (scratch / "ido-5.3-ncc").exists()
    _fake(scratch, "ido-5.3", FIVE)
    assert toolchains.installed("ido-5.3-ncc") is not None
    row = next(r for r in toolchains.status() if r["id"] == "ido-5.3-ncc")
    assert row["installed"] and not row["missing_dependencies"]


def test_the_folder_is_ido_71_with_the_back_end_of_53(scratch):
    seven, five = _fake(scratch, "ido-7.1", SEVEN), _fake(scratch, "ido-5.3", FIVE)
    folder = toolchains.require("ido-5.3-ncc")
    assert folder == scratch / "ido-5.3-ncc"
    for name in SEVEN:
        assert (folder / name).read_text() == f"{'ido-5.3' if name in BACK_END else 'ido-7.1'}:{name}"
    assert not (folder / "libc.so").exists()  # nothing else of IDO 5.3's
    assert all(not f.is_symlink() for f in folder.iterdir())  # copies: the sandbox mounts this one folder
    manifest = json.loads((folder / toolchains.MANIFEST).read_text())
    assert manifest["id"] == "ido-5.3-ncc" and manifest["license_accepted"]
    # the parents are as they were, and nothing was left beside them
    assert sorted(f.name for f in seven.iterdir()) == sorted((*SEVEN, toolchains.MANIFEST))
    assert (five / "uopt").read_text() == "ido-5.3:uopt" and (seven / "uopt").read_text() == "ido-7.1:uopt"
    assert sorted(f.name for f in scratch.iterdir()) == ["ido-5.3", "ido-5.3-ncc", "ido-7.1"]
    assert toolchains.runtime_dirs("ido-5.3-ncc") == (folder, seven, five)


def test_the_folder_is_made_again_when_a_parent_is_installed_again(scratch):
    _fake(scratch, "ido-7.1", SEVEN)
    five = _fake(scratch, "ido-5.3", FIVE)
    folder = toolchains.require("ido-5.3-ncc")
    before = (folder / toolchains.MANIFEST).read_text()
    assert toolchains.require("ido-5.3-ncc") == folder
    assert (folder / toolchains.MANIFEST).read_text() == before  # nothing changed: left alone
    shutil.rmtree(five)
    five = _fake(scratch, "ido-5.3", FIVE)
    (five / "ugen").write_text("ido-5.3:ugen, installed again")
    manifest = json.loads((five / toolchains.MANIFEST).read_text())
    (five / toolchains.MANIFEST).write_text(json.dumps({**manifest, "installed_at": 2.0}))
    assert (toolchains.require("ido-5.3-ncc") / "ugen").read_text() == "ido-5.3:ugen, installed again"
    assert (folder / "NCC").read_text() == "ido-7.1:NCC"


def test_a_parent_without_a_program_is_an_error_that_says_what_to_do(scratch):
    _fake(scratch, "ido-7.1", SEVEN)
    _fake(scratch, "ido-5.3", [n for n in FIVE if n != "ugen"])
    with pytest.raises(toolchains.ToolchainError, match="needs ugen from ido-5.3.*install ido-5.3 again"):
        toolchains.require("ido-5.3-ncc")
    assert sorted(f.name for f in scratch.iterdir()) == ["ido-5.3", "ido-7.1"]  # no half-made folder


def test_installing_it_downloads_nothing_and_asks_each_parent_for_its_licence(scratch, monkeypatch):
    monkeypatch.setattr(toolchains, "_download", lambda *a, **k: pytest.fail("a mixed compiler downloads nothing"))
    with pytest.raises(toolchains.ToolchainError, match="proprietary"):
        toolchains.install("ido-5.3-ncc", log=lambda *_: None)  # (the parents aren't there, and nobody accepted)
    assert not (scratch / "ido-5.3-ncc").exists()
    _fake(scratch, "ido-7.1", SEVEN)
    _fake(scratch, "ido-5.3", FIVE)
    folder = toolchains.install("ido-5.3-ncc", log=lambda *_: None)
    assert (folder / "as1").read_text() == "ido-5.3:as1" and (folder / "edgcpfe").read_text() == "ido-7.1:edgcpfe"


def _copy_registers(tid, tmp_path):
    cfg = compiler_config(tmp_path / tid, {"compiler": {"toolchain": tid}})
    result = compile_source(cfg, "", SOURCE)
    assert result.ok, result.log
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_BIG_ENDIAN)
    insns = list(md.disasm(extract_function(result.obj, "probe").code, 0))
    return {(i.mnemonic, i.op_str.split(",")[0].lstrip("$")) for i in insns if i.mnemonic in ("lw", "sw")}


def test_the_real_mix_copies_a_block_through_at(tmp_path, monkeypatch):
    """With the user's IDO 7.1 and 5.3 installed: the mix, put together in a scratch folder from copies of them,
    compiles C++ with IDO 5.3's block copy, which the same source under ido-7.1-ncc doesn't have."""
    real = {tid: toolchains.path(tid) for tid in ("ido-7.1", "ido-5.3") if toolchains.installed(tid) is not None}
    if len(real) != 2:
        pytest.skip("needs IDO 7.1 and IDO 5.3 installed (proprietary: accepted in Setup)")
    home = tmp_path / "toolchains"
    for tid, folder in real.items():
        shutil.copytree(folder, home / tid, symlinks=True)
    monkeypatch.setenv("DECOMPNET_TOOLCHAINS", str(home))
    mixed = _copy_registers("ido-5.3-ncc", tmp_path)
    assert {("lw", "at"), ("sw", "at")} <= mixed  # IDO 5.3's code generator
    assert not any(register == "at" for _, register in _copy_registers("ido-7.1-ncc", tmp_path))
    assert (home / "ido-5.3-ncc" / "uopt").read_bytes() == (real["ido-5.3"] / "uopt").read_bytes()
    assert (home / "ido-5.3-ncc" / "edgcpfe").read_bytes() == (real["ido-7.1"] / "edgcpfe").read_bytes()
