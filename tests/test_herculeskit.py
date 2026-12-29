"""Hercules' layout (forks/herculeskit.py), on a homemade copy of it."""

import hashlib
import json
import os

import pytest

from decompnet.forks import herculeskit
from decompnet.forks.project import ForkProject

ROM = b"a homemade rom"


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        "Makefile": "BASENAME := hercules.$(VERSION)\nCC1 := wibo tools/sn/gcc-2.7.2-sn0001/cc1n64.exe\n",
        "tools/setup/setup_libmus.py": "",
        "README.md": f"| US retail | `baserom.z64` | `{hashlib.sha1(ROM).hexdigest()}` |\n",
        "src/a.c": "int f(void) { return 0; }\n",
        "lib/zlib/src/z.c": "int g(void) { return 0; }\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["path"] == herculeskit.ROM
    assert project.setup_commands()[-1][0] == "make"
    assert herculeskit.sources(root) == ["src/a.c", "lib/zlib/src/z.c"]
    rules = herculeskit.makefile(root)
    assert rules.index("CROSS :=") < rules.index("include Makefile") < rules.index("CC1 :=")


def test_objects_become_targets_only_from_the_users_rom(tmp_path):
    root = layout(tmp_path)
    base = root / "build/us/src/a.o"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"object")
    built = root / herculeskit.BUILT
    built.write_bytes(b"something else")
    with pytest.raises(ValueError, match="did not reproduce"):
        herculeskit.write_objdiff(root)
    built.write_bytes(ROM)
    later = base.stat().st_mtime_ns + 1_000_000_000
    os.utime(built, ns=(later, later))
    assert herculeskit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert [u["name"] for u in config["units"]] == ["src/a"]
