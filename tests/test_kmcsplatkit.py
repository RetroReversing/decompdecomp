"""A splat project built with KMC GCC and the KMC assembler (forks/kmcsplatkit.py), on a homemade copy."""

import hashlib
import json
import os

import pytest

from decompnet.forks import kmcsplatkit
from decompnet.forks.project import ForkProject

ROM = b"a homemade rom"


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        "Makefile": "KMCAS := tools/compilers/binutils-2.6/as\n",
        kmcsplatkit.PREP: "",
        "toy.yaml": "name: Toy\n",
        "toy.sha1": f"{hashlib.sha1(ROM).hexdigest()}  build/toy.z64\n",
        "src/game/a.c": "int f(void) { return 0; }\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_uses_the_apps_compilers(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["path"] == kmcsplatkit.ROM and needs["sha1"] == hashlib.sha1(ROM).hexdigest()
    assert [c[-1] for c in project.setup_commands()] == ["setup", "check"]
    rules = kmcsplatkit.makefile(root)
    assert "include Makefile" in rules and "KMCAS := $(CC_DIR)/as" in rules


def test_objects_become_targets_only_from_the_users_rom(tmp_path):
    root = layout(tmp_path)
    base = root / "build/src/game/a.o"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"object")
    built = root / "build/toy.z64"
    built.write_bytes(b"something else")
    with pytest.raises(ValueError, match="did not reproduce"):
        kmcsplatkit.write_objdiff(root)
    built.write_bytes(ROM)
    later = base.stat().st_mtime_ns + 1_000_000_000
    os.utime(built, ns=(later, later))
    assert kmcsplatkit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert [u["name"] for u in config["units"]] == ["game/a"]
    assert (root / kmcsplatkit.EXPECTED / "game/a.o").read_bytes() == b"object"
