"""Banshee64/offroad-decomp's layout (forks/offroadkit.py), on a homemade copy of it."""

import json

import pytest

from decompnet.forks import offroadkit
from decompnet.forks.project import ForkProject

SHA = "a" * 40


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        offroadkit.MANIFEST: "name\tnext_label\tbyte_count\n",
        offroadkit.HELPER: "",
        offroadkit.CHECKSUM: f"{SHA}  baseroms/offroad.us.z64\n",
        "src/game/car.c": "/* module: 0x80000450 0x80000470 */\n/* kmc-flags: -g */\nint f(void) { return 0; }\n",
        "src/audio/seq.c": "/* module: 0x80050000 0x80050010 */\n/* ido: 5.3 */\nint g(void) { return 0; }\n",
        "src/game/draft.c": "int not_a_module(void) { return 0; }\n",
        "src/c_targets/func_80000470.c": "int func_80000470(void) { return 0; }\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_each_file_gets_its_compiler(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["sha1"] == SHA and needs["path"] == offroadkit.ROM
    assert project.setup_commands()[0][-1] == "verify"
    assert offroadkit.sources(root) == ["src/game/car.c", "src/audio/seq.c", "src/c_targets/func_80000470.c"]
    car, seq, single = [line for line in offroadkit.makefile(root).split("\n") if line.startswith("\t$(")]
    assert car.startswith("\t$(KMC_CC)") and " -g " in car
    assert seq.startswith("\t$(IDO_CC)") and "-mips1" in seq
    assert " -g " not in single


def test_only_files_that_all_match_become_targets(tmp_path):
    root = layout(tmp_path)
    base = root / offroadkit.BUILD / "src/game/car.o"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"object")
    ledger = root / offroadkit.LEDGER
    ledger.write_text(json.dumps({"matched": [], "different": ["src/game/car.c"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        offroadkit.write_objdiff(root)
    ledger.write_text(json.dumps({"matched": ["src/game/car.c"], "different": []}), encoding="utf-8")
    assert offroadkit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert [u["name"] for u in config["units"]] == ["game/car"]
    assert (root / offroadkit.EXPECTED / "game/car.o").read_bytes() == b"object"
