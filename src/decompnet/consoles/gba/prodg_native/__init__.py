"""Native Apple Silicon versions of ProDG for GBA's four compilers (toolchains.toml, prodg-gba-2.95.2), made on the
user's computer when the pack is installed: about four times as fast as under wibo and Rosetta.

They are GCC builds nobody has the changed source of, so they aren't rebuilt from source: recompile.py translates each
original program's x86 code to C, clang builds that with runtime.c (what the programs ask of Windows: files, memory),
and the result reads its data from the original .exe, which stays beside it. Nothing is downloaded for it.

A native compiler exits with TRAP_STATUS for anything it can't do, and the kit's command then runs the original
(kits/prodggba.py), so it can be missing or fail, never change what a file compiles to. Compared with the originals on
the preprocessed C and C++ of 29 Game Boy Advance decomps at eight sets of flags: the same assembly, messages and exit
status in all but three of 2,000 runs, and there the original crashes and the native one hands over to it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
COMPILERS = ("cc1thm", "cc1arm", "cc1plthm", "cc1plarm")
TRAP_STATUS = 97  # (runtime.c)
CFLAGS = ("-O2", "-std=gnu11", "-fno-strict-aliasing", "-fwrapv", "-ffp-contract=off", "-w")
# what each is checked on before it's kept: calls, a switch, division, floating point, a string and a structure
SAMPLE = """typedef struct { int hp; short at[4]; char *name; } unit;
extern int table(int); extern unit units[8];
double half(int a) { return a * 0.5 + 1.25; }
int pick(int a, int b) { switch (a) { case 0: return b / 3; case 1: return b % 7; case 2: return table(b);
  case 3: return b << 2; case 4: return -b; case 5: return a * b; } return (int)half(b); }
int sum(unit *u, int n) { int i, t = 0; for (i = 0; i < n; i++) { t += u[i].hp + u[i].at[i & 3]; u[i].name = "none"; }
  return t; }
"""


class NativeError(RuntimeError):
    """Why the native compilers couldn't be made."""


def _run(argv, timeout: float) -> None:
    done = subprocess.run([str(a) for a in argv], capture_output=True, text=True, timeout=timeout)
    if done.returncode:
        raise NativeError(f"{Path(argv[0]).name} failed: {(done.stderr or done.stdout).strip()[-400:]}")


def translate(program: Path, out: Path, work: Path, workers: int = 4) -> None:
    """The native version of one program, at `out`."""
    _run([sys.executable, HERE / "recompile.py", program, work], 300)

    def compile_(source: Path) -> None:
        _run(["/usr/bin/nice", "-n", "10", "clang", *CFLAGS, f"-I{HERE}", "-c", source, "-o", source.with_suffix(".o")], 600)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(compile_, sorted(work.glob("*.c"))))
    _run(["clang", *CFLAGS, f"-I{HERE}", HERE / "runtime.c", *sorted(work.glob("*.o")), "-lm", "-lpthread", "-o", out], 300)


def same(native: Path, program: Path, runner: Path, work: Path) -> bool:
    """Whether the native version compiles the sample to what the original does, at two levels."""
    source = work / "sample.i"
    source.write_text(SAMPLE, encoding="utf-8")
    for level in ("-O2", "-O0"):
        written = []
        for start in ([native, program], [runner, program]):
            out = work / "sample.s"
            out.unlink(missing_ok=True)
            try:
                done = subprocess.run([*map(str, start), "-quiet", "-mthumb-interwork", level, source.name, "-o", out.name],
                                      cwd=work, capture_output=True, timeout=60)
            except (OSError, subprocess.TimeoutExpired):
                return False
            if done.returncode or not out.is_file():
                return False
            written.append(out.read_bytes())
        if written[0] != written[1]:
            return False
    return True


def build(folder: Path, runner: Path, log=print) -> list[str]:
    """Makes `<name>-native` beside each of the compilers in `folder`, keeping those that agree with the original run
    by `runner` (wibo). Returns the ones kept; the compilers without one run as before."""
    log("  building native versions of the ProDG compilers for this Mac (first install only, a few minutes)")
    workers = max(1, (os.cpu_count() or 2) // 4)  # each of the two made at a time
    kept = []

    def one(name: str) -> None:
        program, out = folder / f"{name}.exe", folder / f"{name}-native"
        with tempfile.TemporaryDirectory(prefix=f"decomp-{name}-") as tmp:
            work, made = Path(tmp), Path(tmp) / "native"
            try:
                translate(program, made, work / "c", workers)
                if not same(made, program, runner, work):
                    raise NativeError("it doesn't compile the sample as the original does")
                shutil.copy2(made, out)
                kept.append(name)
            except (NativeError, OSError, subprocess.SubprocessError) as error:
                out.unlink(missing_ok=True)
                log(f"  {name}: no native version, so it runs through wibo ({error})")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, COMPILERS))
    if kept:
        log(f"  native: {', '.join(sorted(kept))}")
    return sorted(kept)
