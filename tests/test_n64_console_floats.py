"""The port calculates with floats as the console does (port_wasm/console_floats.h): results too small for a normal
float are 0 while the thread's FCR31 says so, and sinf and cosf are libultra's, not this computer's."""
from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path

import pytest

from decompnet.consoles.n64 import recomp
from decompnet.port.wasm import android, miyoo, retroid, steamdeck

N64 = Path(recomp.__file__).parent
KIT = N64 / "port_wasm"
HOST = (KIT / "host.c").read_text(encoding="utf-8")
CC = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
needs_cc = pytest.mark.skipif(CC is None, reason="no C compiler")


def _line(start: str) -> str:
    return next(line for line in HOST.splitlines() if line.startswith(start))


def _run(tmp_path, source: str) -> list[str]:
    (tmp_path / "t.c").write_text('#include <pthread.h>\n#include <stdio.h>\n#include "console_floats.h"\n'
                                  "static uint32_t bits(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }\n"
                                  "static float number(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }\n" + source)
    done = subprocess.run([CC, "-O1", "-ffp-contract=off", "-I", str(KIT), "-o", str(tmp_path / "t"),
                           str(tmp_path / "t.c"), "-lpthread"], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return subprocess.run([str(tmp_path / "t")], capture_output=True, text=True, check=True, timeout=30).stdout.split()


@needs_cc
@pytest.mark.skipif(platform.machine().lower() not in ("arm64", "aarch64", "x86_64", "amd64"), reason="another CPU")
def test_tiny_results_are_zero_as_each_threads_own_fcr31_says(tmp_path):
    """The host kept the FCR31 libultra starts a thread with (FS set) and never told the CPU, so a product the console
    makes 0 stayed 0041558F. A game that clears FS on one thread changes that thread alone. Built from the host's own
    line for the exchange, so the setting it applies is the one tested."""
    out = _run(tmp_path, "typedef uint32_t u32; struct w2c_env { int unused; };\n"
               + _line("static _Thread_local uint32_t fcsr") + "\n"
               + _line("u32 w2c_env_0x5F_builtin_mips_exchange_fcsr") + r"""
static uint32_t tiny(void) { volatile float a = 1.2e-38f, b = 0.5f; volatile float r = a * b; return bits(r); }
static void *other(void *p) {
    (void)p;
    console_float_mode(CONSOLE_FCSR);
    printf("%08X ", tiny());
    printf("%08X ", w2c_env_0x5F_builtin_mips_exchange_fcsr(0, 0x800));
    printf("%08X ", tiny());
    return 0;
}
int main(void) {
    printf("%08X ", tiny());
    console_float_mode(CONSOLE_FCSR);
    pthread_t t;
    pthread_create(&t, 0, other, 0);
    pthread_join(t, 0);
    printf("%08X %08X", tiny(), w2c_env_0x5F_builtin_mips_exchange_fcsr(0, CONSOLE_FCSR));
    return 0;
}
""")
    assert out == ["0041558F", "00000000", "01000800", "0041558F", "00000000", "01000800"]


# (angle, sinf, cosf) as bits, from libultra's own sinf.c and cosf.c; the last four sines are ones macOS's sinf rounds up
ANGLES = [(0x3F000000, 0x3EF57744, 0x3F60A940), (0x3F800000, 0x3F576AA4, 0x3F0A5141),
          (0x3FC00000, 0x3F7F5BD5, 0x3D90DEAA), (0x40000000, 0x3F68C7B7, 0xBED51133),
          (0x40490FDB, 0xB3BBBD2E, 0xBF800000), (0xC0200000, 0xBF193578, 0xBF4D17BF),
          (0x41200000, 0xBF0B44F8, 0xBF56CD64), (0x42C80000, 0xBF01A12E, 0x3F5CC0EE),
          (0x3727C5AC, 0x3727C5AC, 0x3F800000), (0x4D800000, 0, 0), (0x7F800000, 0, 0),
          (0x3D553C78, 0x3D5523D0, None), (0x3D786625, 0x3D783F2C, None),
          (0x3D8F5B87, 0x3D8F3D90, None), (0x3DC5BBA5, 0x3DC56D09, None)]


@needs_cc
def test_sinf_and_cosf_give_libultras_bits(tmp_path):
    out = _run(tmp_path, "int main(void) { static const uint32_t a[] = {" + ", ".join(hex(a) for a, *_ in ANGLES) + r"""};
    for (unsigned i = 0; i < sizeof a / 4; i++)
        printf("%08X %08X\n", bits(console_sinf(number(a[i]))), bits(console_cosf(number(a[i]))));
    float nan = number(0x7FC00000u);
    printf("%d %d", console_sinf(nan) != console_sinf(nan), console_cosf(nan) != console_cosf(nan));
    return 0;
}
""")
    for i, (angle, sine, cosine) in enumerate(ANGLES):
        assert int(out[2 * i], 16) == sine, hex(angle)
        assert cosine is None or int(out[2 * i + 1], 16) == cosine, hex(angle)
    assert out[-2:] == ["1", "1"]


def test_everything_that_runs_the_games_code_takes_the_consoles_floats():
    """The host's boot thread and game threads, and the harness the behaviour check compares them with: one of them alone
    would report the computer's float mode as a difference in the game's C."""
    thread = HOST[HOST.index("static void *host_entry("):]
    assert thread.index("console_float_mode(CONSOLE_FCSR)") < thread.index("port_func(me->entry)")
    main = HOST[HOST.index("int main(int argc"):]
    assert main.index("console_float_mode(CONSOLE_FCSR)") < main.index("return port_call(") < main.index("boot_call()")
    runtime = (N64 / "recomp_runtime.c").read_text(encoding="utf-8")
    assert "console_float_mode(CONSOLE_FCSR)" in runtime[runtime.index("int main("):]
    for name in ("sinf", "cosf"):
        assert f"return console_{name}(x);" in _line(f"f32 w2c_env_{name}(")


@pytest.mark.parametrize("build", [android, miyoo, retroid, steamdeck])
def test_handheld_builds_round_each_operation(build):
    assert "-ffp-contract=off" in build.FLAGS
