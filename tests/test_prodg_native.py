"""Native versions of ProDG for GBA's compilers (consoles/gba/prodg_native): the translator on a homemade Windows
program, the command's fallback, and, where the pack is installed with them, the same code as the originals'."""

import os
import shutil
import struct
import subprocess
import sys

import pytest

from decompnet import toolchains
from decompnet.consoles.gba import prodg_native
from decompnet.kits import prodggba

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the pack's Windows programs need no native version there")
PACK = "prodg-gba-2.95.2"


def windows_program(path, jump: int) -> None:
    """A 32-bit program that ends with ExitProcess(5), when `jump` (jl or jg) skips the instruction after it."""
    code = bytes.fromhex("b805000000" "e807000000" "50" "ff1540204000" "8d0480" "83e81e") + bytes([jump, 1])
    code += bytes.fromhex("cc" "f7d8" "c3")  # int3, neg eax, ret
    data = bytearray(0x200)
    struct.pack_into("<5I", data, 0, 0x2030, 0, 0, 0x2060, 0x2040)  # the import directory
    for table in (0x30, 0x40):
        struct.pack_into("<I", data, table, 0x2050)
    data[0x52:0x5E] = b"ExitProcess\0"
    data[0x60:0x6D] = b"KERNEL32.dll\0"
    head = bytearray(0x200)
    head[:2] = b"MZ"
    struct.pack_into("<I", head, 60, 0x40)
    struct.pack_into("<4sHHIIIHH", head, 0x40, b"PE\0\0", 0x14C, 2, 0, 0, 0, 224, 0x10F)
    struct.pack_into("<I", head, 0x40 + 40, 0x1000)  # entry point
    struct.pack_into("<I", head, 0x40 + 52, 0x400000)
    struct.pack_into("<I", head, 0x40 + 128, 0x2000)
    for n, (name, va) in enumerate(((b".text", 0x1000), (b".rdata", 0x2000))):
        struct.pack_into("<8sIIII", head, 0x40 + 24 + 224 + 40 * n, name, 0x200, va, 0x200, 0x200 * (n + 1))
    path.write_bytes(head + code.ljust(0x200, b"\x90") + data)


@pytest.mark.skipif(shutil.which("clang") is None, reason="needs clang")
def test_a_translated_program_runs_and_gives_up_on_what_it_cannot_do(tmp_path):
    for name, jump, status in (("taken", 0x7C, 5), ("not", 0x7F, prodg_native.TRAP_STATUS)):
        program, native = tmp_path / f"{name}.exe", tmp_path / f"{name}-native"
        windows_program(program, jump)
        prodg_native.translate(program, native, tmp_path / name)
        assert subprocess.run([native, program], timeout=30).returncode == status
    # another file than the one it was made from: refused, since the code and the data must be the same program's
    assert subprocess.run([native, tmp_path / "taken.exe"], capture_output=True, timeout=30).returncode == prodg_native.TRAP_STATUS


@pytest.mark.parametrize("status, ran, ok", [(0, "native", True), (97, "native wibo", True), (33, "native", False),
                                             (None, "wibo", True)])
def test_the_original_runs_only_when_the_native_compiler_is_missing_or_gives_up(tmp_path, status, ran, ok):
    def tool(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"#!/bin/sh\nfor o; do :; done\n{text}\n")
        path.chmod(0o755)

    log = tmp_path / "ran"
    tool(tmp_path / "arm/bin/arm-none-eabi-cpp", 'echo > "$o"')
    tool(tmp_path / "arm/bin/arm-none-eabi-as", ": > \"$3\"")
    tool(tmp_path / "wibo/wibo", f'printf " wibo" >> "{log}"; echo > "$o"')
    if status is not None:
        tool(tmp_path / "tc/bin/cc1thm-native", f'printf " native" >> "{log}"; echo > "$o"; exit {status}')
    (tmp_path / "a.c").write_text("")
    places = {"{tc}": tmp_path / "tc", "{tc:wibo}": tmp_path / "wibo", "{tc:arm-gnu}": tmp_path / "arm",
              "{src}": tmp_path / "a.c", "{obj}": tmp_path / "a.o", "{include}": tmp_path, "{flags}": "-O2"}
    argv = list(prodggba.command("bin", "include", native=True))
    for name, value in places.items():
        argv = [a.replace(name, str(value)) for a in argv]
    assert (subprocess.run(argv, timeout=30).returncode == 0) is ok
    assert log.read_text().split() == ran.split()


def test_only_the_pack_uses_native_versions_and_a_failed_one_leaves_the_original(tmp_path, monkeypatch):
    assert all("-native" in toolchains.get(t).cmd[2] for t in (PACK, f"{PACK}-arm"))
    assert "-native" not in prodggba.command("bin", "include")[2]  # (nothing is written to the user's own copy)

    def fails(*_args):
        raise prodg_native.NativeError("no clang")

    monkeypatch.setattr(prodg_native, "translate", fails)
    said = []
    assert prodg_native.build(tmp_path, tmp_path / "wibo", said.append) == [] and list(tmp_path.iterdir()) == []
    assert any("runs through wibo" in line for line in said)


@pytest.mark.parametrize("name", prodg_native.COMPILERS)
def test_a_native_compiler_writes_what_the_original_does(tmp_path, name):
    folder = toolchains.path(PACK) / "bin"
    if toolchains.installed(PACK) is None or not os.access(folder / f"{name}-native", os.X_OK):
        pytest.skip("needs the ProDG for GBA pack with its native compilers (Apple Silicon)")
    assert prodg_native.same(folder / f"{name}-native", folder / f"{name}.exe", toolchains.path("wibo") / "wibo", tmp_path)
