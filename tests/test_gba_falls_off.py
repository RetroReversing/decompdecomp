"""A function that can end without returning a value runs from its instructions: callers read what the register holds."""
from types import SimpleNamespace

import pytest

from decompnet import toolchains
from decompnet.consoles.gba.matched import pipeline as matched
from decompnet.consoles.gba.native import pipeline as native
from decompnet.consoles.gba.native import translate

FALLS = "int f(int a) { if (a) return 1; }\n"


@pytest.mark.parametrize("c, falls", [
    (FALLS, True),
    ("int f(int a) { a++; }\n", True),
    ("int f(int a) { if (a) return; return 1; }\n", True),
    ("int f(int a) { return a; }\n", False),
    ("void f(int a) { (void)a; }\n", False),
])
def test_clang_says_which_functions_end_without_a_value(tmp_path, c, falls):
    if not toolchains.installed("zig"):
        pytest.skip("zig isn't installed")
    src = tmp_path / "f.c"
    src.write_text(c, encoding="utf-8")
    env = {"ZIG_GLOBAL_CACHE_DIR": str(tmp_path / "zig"), "ZIG_LOCAL_CACHE_DIR": str(tmp_path / "zig"), "PATH": "/usr/bin:/bin"}
    done = matched._ir(src, tmp_path / "f.ll", tmp_path, {"zig": toolchains.binary("zig")}, env)
    assert matched.falls_off(done) is falls


def test_the_native_build_sets_it_aside():
    place = SimpleNamespace(canonical=lambda n: n, signatures={})
    assert native.short_calls({"a": {"falls_off": True}, "b": {}}, place, ["a", "b"]) == {"a": matched.FALLS_OFF}


def test_an_address_read_both_ways_has_one_case():
    cases = translate._cases({(0x08000010, False), (0x08000010, True), (0x08000020, True)})
    assert cases == " case 0x08000010u: if (t & 1u) goto Lt08000010; goto La08000010; case 0x08000020u: goto Lt08000020;"
