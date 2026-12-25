"""Build Demo Bounce, a small Game Boy Advance game that can be played: tiles, sprites, buttons, sound, DMA, BIOS calls and
two interrupts, all its own (CC0). It checks what plays a GBA project frame by frame, which Demo Quest GBA
(../demo-gba, whose loop never waits for the screen) can't. Built the same way: the preprocessor, agbcc, the GNU assembler.

    uv run python projects/demo-gba-play/build.py [FOLDER] [--cases] [--unfilled] [--tables]
        ->  build/demobounce.gba and demobounce.elf (with symbols)

Needs the pinned agbcc and Arm GNU toolchains; they install on first use (free software).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from decompnet import toolchains
from decompnet.consoles.gba import header

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parent / "demo-gba"  # its division helpers and linker script


def build(out: Path, cases: bool = False, unfilled: bool = False, tables: bool = False) -> Path:
    """`cases`: with play.c's MATCHED_CASES, the constructs the matched build's tests need (--cases). `unfilled`: with
    its UNFILLED, a function that copies locals it never filled (--unfilled). `tables`: with its SCENE_TABLES, records
    holding pointers that only a run shows are used (--tables)."""
    def run(argv):
        res = subprocess.run([str(a) for a in argv], capture_output=True, text=True, cwd=out)
        if res.returncode:
            sys.exit(f"failed: {' '.join(map(str, argv))}\n{res.stdout}{res.stderr}")

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    agbcc = toolchains.ensure("agbcc", log=print)
    arm = toolchains.ensure("arm-gnu", log=print) / "bin"
    for src in (HERE / "play.c", RUNTIME / "gbart.c"):
        stem = src.stem
        run([arm / "arm-none-eabi-cpp", "-nostdinc", "-undef", "-I", agbcc / "include",
             *(["-DMATCHED_CASES"] if cases else []), *(["-DUNFILLED"] if unfilled else []),
             *(["-DSCENE_TABLES"] if tables else []), src, "-o", f"{stem}.i"])
        run([agbcc / "bin" / "agbcc", *toolchains.get("agbcc").flags, "-fhex-asm", f"{stem}.i", "-o", f"{stem}.s"])
        run([arm / "arm-none-eabi-as", "-mcpu=arm7tdmi", "-o", f"{stem}.o", f"{stem}.s"])
    run([arm / "arm-none-eabi-as", "-mcpu=arm7tdmi", "-o", "crt0.o", HERE / "crt0.s"])
    run([arm / "arm-none-eabi-ld", "-T", RUNTIME / "rom.ld", "-o", "demobounce.elf", "crt0.o", "play.o", "gbart.o"])
    run([arm / "arm-none-eabi-objcopy", "-O", "binary", "demobounce.elf", "demobounce.gba"])
    rom = bytearray((out / "demobounce.gba").read_bytes())
    if any(rom[header.LOGO_START:header.LOGO_END]):
        sys.exit("the built ROM's logo area isn't blank: Nintendo's logo must never be in this repository")
    rom[header.CHECKSUM] = header.checksum(rom)
    (out / "demobounce.gba").write_bytes(bytes(rom))
    print(f"built {out / 'demobounce.gba'} ({len(rom)} bytes)")
    return out / "demobounce.gba"


if __name__ == "__main__":
    flags = ("--cases", "--unfilled", "--tables")
    args = [a for a in sys.argv[1:] if a not in flags]
    build(Path(args[0]).resolve() if args else HERE / "build", *(flag in sys.argv for flag in flags))
