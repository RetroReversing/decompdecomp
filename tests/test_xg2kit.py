"""XG2's layout (forks/xg2kit.py), on a homemade copy of it."""

import json
import struct

from decompnet.forks import xg2_unit, xg2kit
from decompnet.forks.project import ForkProject


def layout(tmp_path):
    root = tmp_path / "game"
    for rel, text in {
        "tools/cc.py": 'TC = "toolchain/gcc2.8.1sn"\n',
        "tools/extract_code.py": "",
        "xg2_main.yaml": "name: game\n",
        "port/drafts/80000010.c": "",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


def test_the_layout_is_recognised_and_listed(tmp_path):
    root = layout(tmp_path)
    project = ForkProject(root)
    assert project.detect_platform() == "n64"
    assert project.needs()["path"] == xg2kit.ROM
    (root / ".decomp-wtf").mkdir(exist_ok=True)
    (root / xg2kit.PLAN).write_text(json.dumps({"units": [
        {"name": "src/funcs/80000000", "source": "src/funcs/80000000.c"},
        {"name": "port/drafts/80000010", "source": "port/drafts/80000010.c"}]}), encoding="utf-8")
    assert xg2kit.write_objdiff(root, log=lambda *_: None)
    units = json.loads((root / "objdiff.json").read_text(encoding="utf-8"))["units"]
    assert [u["metadata"]["complete"] for u in units] == [True, False]


def test_an_unfinished_function_ends_after_its_last_return():
    words = [0x27BDFFF8, xg2_unit.RETURN, 0x27BD0008, 0, 0]
    code = struct.pack(">5I", *words)
    assert xg2_unit.end_of(code, 0, len(code)) == 12
    assert xg2_unit.end_of(code, 0, 4) is None
