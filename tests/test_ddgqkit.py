"""Donald Duck's one-function-a-file layout (forks/ddgqkit.py), on a homemade copy of it."""

import json

import pytest

from decompnet.forks import ddgqkit
from decompnet.forks.project import ForkProject

SHA = "a" * 40


def layout(tmp_path):
    root = tmp_path / "game"
    readme = f"| Release | Default path | Size | SHA-1 |\n| USA · NDQE | `roms/ddgq.us.z64` | 20 MiB | `{SHA}` |\n"
    for rel, text in {**dict.fromkeys(ddgqkit.MARKERS, ""), "README.md": readme,
                      "matching/src/a/f.c": "int f(void) { return 0; }\n"}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_checked_around_the_build(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["sha1"] == SHA and needs["path"] == ddgqkit.ROM
    assert [c[-1] for c in project.setup_commands()] == ["plan", "objects", "verify"]


def test_only_identical_files_become_targets(tmp_path):
    root = layout(tmp_path)
    base = root / ddgqkit.BUILD / "matching/src/a/f.o"
    base.parent.mkdir(parents=True)
    base.write_bytes(b"object")
    ledger = root / ddgqkit.LEDGER
    found = {"matched": [], "together": [], "different": ["matching/src/a/f.c"]}
    ledger.write_text(json.dumps(found), encoding="utf-8")
    with pytest.raises(ValueError, match="do not match"):
        ddgqkit.write_objdiff(root)
    ledger.write_text(json.dumps({"matched": ["matching/src/a/f.c"], "together": [], "different": []}), encoding="utf-8")
    assert ddgqkit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert [u["name"] for u in config["units"]] == ["a/f"]
    assert (root / ddgqkit.EXPECTED / "a/f.o").read_bytes() == b"object"
