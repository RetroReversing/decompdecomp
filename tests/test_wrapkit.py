"""N64 decomps built through a compiler wrapper in decomp/ (forks/wrapkit.py), on a homemade layout."""

import hashlib
import json
import os

import pytest

from decompnet.forks import wrapkit
from decompnet.forks.project import ForkProject

ROM = b"homemade cartridge"
MD5 = hashlib.md5(ROM).hexdigest()

MAKEFILE = """BUILD := build
CC_WRAP := $(PYTHON) tools/sn64_cc_wrap.py
ROM_OUT := $(BUILD)/game.z64

$(BUILD)/main/main.o: src/matching/main.c include/a.h
\t@mkdir -p $(dir $@)
\t$(CC_WRAP) --profile=ido53_o2 -o $@ $<

$(BUILD)/main/entry.o: extracted/asm/entry.s
\t$(AS) -o $@ $<
"""


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        "README.md": f"# Game\n\nMD5: `{MD5}`\n",
        "decomp/Makefile": MAKEFILE,
        "decomp/tools/sn64_cc_wrap.py": 'P = "--profile=ido53_o2"\n',
        "decomp/src/matching/main.c": "int f(void) { return 0; }\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    (root / ".git" / "info").mkdir(parents=True)
    return root


def test_the_layout_is_recognised_and_asks_for_the_rom(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert wrapkit.detect(root)
    assert wrapkit.units(root) == [("main/main", "src/matching/main.c")]
    assert project.detect_platform() == "n64"
    needs = project.needs()
    assert needs["auto"] and needs["path"] == "baserom.z64" and needs["md5"] == [MD5]
    assert project.setup_commands()[0] == ["make", "-C", "decomp", "extract"]


def test_another_project_is_not_taken_for_it(tmp_path):
    root = layout(tmp_path)
    (root / "README.md").write_text("# Game\n", encoding="utf-8")
    assert not wrapkit.detect(root)


def test_the_compilers_are_linked_and_the_repository_is_left_alone(tmp_path):
    root = layout(tmp_path)
    store = tmp_path / "installs"
    for pack, files in {"ido-5.3": ["cc", "cfe"],
                        "binutils-mips": [f"mips-ps2-decompals-{t}" for t in wrapkit._BINUTILS]}.items():
        for name in files:
            (store / pack).mkdir(parents=True, exist_ok=True)
            (store / pack / name).write_text("", encoding="utf-8")
    asked = []
    assert wrapkit.prepare(root, install=asked.append, folder=lambda pack: store / pack)
    assert asked == ["ido-5.3", "binutils-mips"]
    assert (root / wrapkit.TOOLCHAIN / "ido53" / "cfe").is_symlink()
    assert (root / wrapkit.TOOLCHAIN / "binutils/usr/bin/mips-linux-gnu-as").is_symlink()
    assert (root / "decomp/Makefile").read_text(encoding="utf-8") == MAKEFILE
    assert "include Makefile" in (root / "decomp/GNUmakefile").read_text(encoding="utf-8")
    excluded = (root / ".git/info/exclude").read_text(encoding="utf-8").split()
    assert {"/objdiff.json", "/decomp/expected/", "/baserom.z64"} <= set(excluded)


def test_only_a_build_identical_to_the_rom_becomes_the_target(tmp_path):
    root = layout(tmp_path)
    build = root / "decomp/build"
    (build / "main").mkdir(parents=True)
    (build / "main/main.o").write_bytes(b"object")
    (build / "game.z64").write_bytes(b"something else")
    with pytest.raises(ValueError, match="did not reproduce"):
        wrapkit.write_objdiff(root)
    assert not (root / "decomp/expected").exists()
    (build / "game.z64").write_bytes(ROM)
    assert wrapkit.write_objdiff(root, log=lambda *_: None)
    config = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))
    assert config["units"][0]["metadata"]["source_path"] == "decomp/src/matching/main.c"
    assert (root / "decomp/expected/main/main.o").read_bytes() == b"object"
    later = (build / "game.z64").stat().st_mtime + 5
    os.utime(build / "main/main.o", (later, later))
    with pytest.raises(ValueError, match="rebuilt after"):
        wrapkit.write_objdiff(root)
