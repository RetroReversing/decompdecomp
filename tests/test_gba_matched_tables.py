"""The matched build's objects hold no data of their own: its module has no memory to load it into."""
import subprocess

import pytest

from decompnet import toolchains
from decompnet.consoles.gba.matched import pipeline

SWITCH = """int f(int x) {
    switch (x) { case 0: return 41; case 1: return 7; case 2: return 93; case 3: return 12; case 4: return 55;
                 case 5: return 3; case 6: return 88; case 7: return 21; default: return 0; }
}
"""


def test_a_switch_makes_no_lookup_table(tmp_path):
    if not toolchains.installed("zig"):
        pytest.skip("Zig isn't installed")
    zig = str(toolchains.ensure("zig") / "zig")
    source, ir, obj = tmp_path / "f.c", tmp_path / "f.ll", tmp_path / "f.o"
    source.write_text(SWITCH)
    subprocess.run([zig, "cc", *pipeline.CLANG, "-O0", "-Xclang", "-disable-O0-optnone", "-S", "-emit-llvm", source, "-o", ir], check=True)
    subprocess.run([zig, "cc", *pipeline.OBJECT_FLAGS, ir, "-o", obj], check=True)
    assert b".rodata" not in obj.read_bytes()
