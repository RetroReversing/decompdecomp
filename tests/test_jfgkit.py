"""Jet Force Gemini's layout (forks/jfgkit.py), on a homemade copy of it."""

import hashlib
import json
import os

import pytest

from decompnet.forks import jfgkit
from decompnet.forks.project import ForkProject

ROM = b"a homemade rom"


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        "Makefile": "TARGET := build/jfg.us\n",
        "tools/import_sdk.py": "",
        "tools/sdk_inputs.json": json.dumps({"files": {"libultra/src/a.c": {}}}),
        "README.md": f"| USA | `baseroms/baserom.us.z64` | `{hashlib.sha1(ROM).hexdigest()}` |\n",
        "ver/jfg.us.ld": "build/src/game.c.o(.text);\nbuild/src/hasm/entry.s.o(.text);\n",
        "src/game.c": "int f(void) { return 0; }\n",
        "src/unused.c": "int g(void) { return 0; }\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_the_sdk_is_asked_for(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["path"] == jfgkit.ROM
    assert jfgkit.sources(root) == ["src/game.c"]
    assert jfgkit.missing_sdk(root) == ["libultra/src/a.c"]
    with pytest.raises(ValueError, match="import_sdk"):
        jfgkit.prepare(root, install=lambda _tid: None)
    rules = jfgkit.makefile(root)
    assert rules.index("include Makefile") < rules.index("CC :=")


def test_objects_become_targets_only_from_the_users_rom(tmp_path):
    root = layout(tmp_path)
    base = root / "build/src/game.c.o"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"object")
    built = root / jfgkit.BUILT
    built.write_bytes(b"something else")
    with pytest.raises(ValueError, match="did not reproduce"):
        jfgkit.write_objdiff(root)
    built.write_bytes(ROM)
    later = base.stat().st_mtime_ns + 1_000_000_000
    os.utime(built, ns=(later, later))
    assert jfgkit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert [u["name"] for u in config["units"]] == ["src/game"]
