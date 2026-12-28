"""jeff-strutb/brally's Top Gear Rally layout (forks/tgrkit.py), on a homemade copy of it."""

import json

import pytest

from decompnet.forks import tgrkit
from decompnet.forks.project import ForkProject

SHA = "a" * 40


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        tgrkit.GRADER: "",
        tgrkit.REGION: f"REGIONS = {{\n    'usa': dict(name='Game (USA)', code='NGRE',\n                sha1='{SHA}',\n                text_e=1),\n}}\n",
        "src/tgrally/maths/vec.c": "int f(void) { return 0; }\n",
        "src/tgrally/maths/old.c": "/* n64-cflags: -O1 -mips3 */\nint g(void) { return 0; }\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_compiled_as_the_grader_does(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["sha1"] == SHA and needs["path"] == tgrkit.ROM
    assert project.setup_commands()[0] == ["make", "verify"]
    rules = tgrkit.makefile(root).split("\n")
    old, vec = [line for line in rules if line.startswith("\t$(IDO_CC)")]
    assert "-mips3" in old and "-mips2" not in old and "-O1" in old
    assert "-mips2" in vec and "-O2" in vec


def test_only_sources_that_all_match_become_targets(tmp_path):
    root = layout(tmp_path)
    base = root / tgrkit.BUILD / "src/tgrally/maths/vec.o"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"object")
    ledger = root / tgrkit.LEDGER
    ledger.parent.mkdir(parents=True)
    row = "va,name,file,status\n80000000,f,src/tgrally/maths/vec.c,{}\n"
    ledger.write_text(row.format("DIFF"), encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        tgrkit.write_objdiff(root)
    ledger.write_text(row.format("EXACT"), encoding="utf-8")
    assert tgrkit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert [u["name"] for u in config["units"]] == ["maths/vec"]
    assert (root / tgrkit.EXPECTED / "maths/vec.o").read_bytes() == b"object"
