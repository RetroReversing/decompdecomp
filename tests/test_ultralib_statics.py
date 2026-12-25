"""The library table's static functions (tools/ultralib_signatures.py): IDO leaves them out of .symtab, so libultra's
-O3 sprite drawer was in no table and games showed it as hand-written assembly."""
import importlib.util
import subprocess
from pathlib import Path

import pytest

from decompnet import consoles, toolchains
from decompnet.app.twins import object_prints

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("ultralib_signatures", ROOT / "tools" / "ultralib_signatures.py")
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def table():
    lines = Path(consoles.get("n64").sdk_table).read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines if not line.startswith("#")]


def test_the_sprite_drawer_is_in_the_table_with_one_name():
    keys = {key for key, size, name, _ in table() if name == "drawbitmap" and int(size) == 5840}
    assert keys == {"c2a8cbb1027dd78b4ca74bb08a0681915f56c961"}
    assert {name for key, _, name, _ in table() if key in keys} == {"drawbitmap"}


def test_a_static_never_adds_a_second_name_to_a_public_function():
    rows = {("aa", 40, "public"): ["2.0I/libultra"]}
    tool.add_statics(rows, [("same_bytes", "aa", 40, "2.0I/libultra"), ("helper", "bb", 48, "2.0I/libultra"),
                            ("helper", "bb", 48, "2.0I/libultra"), ("helper", "bb", 48, "2.0J/libultra")])
    assert rows == {("aa", 40, "public"): ["2.0I/libultra"], ("bb", 48, "helper"): ["2.0I/libultra", "2.0J/libultra"]}


@pytest.mark.skipif(toolchains.installed("ido-5.3") is None, reason="needs IDO 5.3")
def test_an_ido_static_function_is_read_from_mdebug(tmp_path):
    (tmp_path / "unit.c").write_text(
        "static int helper(int *a, int n) { int i, s = 0; for (i = 0; i < n; i++) s += a[i] * i; return s; }\n"
        "int caller(int *a) { return helper(a, 3) + helper(a + 1, 7); }\n")
    cc = toolchains.path("ido-5.3") / "cc"
    subprocess.run([str(cc), "-c", "-G", "0", "-non_shared", "-mips2", "-O2", "-o", "unit.o", "unit.c"],
                   cwd=tmp_path, check=True)
    data = (tmp_path / "unit.o").read_bytes()
    assert set(object_prints(data)) == {"caller"}  # (IDO leaves the static out of .symtab)
    (name, key, size), = tool.static_prints(data)
    assert name == "helper" and size >= 32 and len(key) == 40
