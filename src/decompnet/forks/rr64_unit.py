"""RR64_Decomp's build, run with the app's compilers: egcs 1.1.0, then SN's asn64, then the repository's own
sn_fixup.py and lnk2elf.py. Run in the project's folder, as `plan JOBS` at setup or `cc SOURCE OBJECT` from make.

`plan` rebuilds the whole game and compares it with the user's ROM byte for byte: only then are the objects of the
C files kept as what each is measured against."""

from __future__ import annotations

import concurrent.futures
import glob
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROM = "baserom.us.z64"
YAML = "roadrash64.yaml"
LINKS = Path(".decomp-wtf/toolchain")
EXPECTED = Path(".decomp-wtf/expected")
PLAN = Path(".decomp-wtf/rr64.json")
CFLAGS = ("-O2", "-mips2", "-mcpu=r4300", "-mno-abicalls", "-fno-PIC", "-G1", "-msplit-addresses",
          "-I", "include", "-I", "src", "-D_LANGUAGE_C", "-D__n64__")
LINKER_SCRIPTS = ("roadrash64.ld", "undefined_syms_auto.txt", "undefined_funcs_auto.txt", "include/boot_syms.ld")


def run(argv: list, **kw) -> None:
    res = subprocess.run([str(a) for a in argv], capture_output=True, text=True, errors="replace",
                         stdin=subprocess.DEVNULL, timeout=600, **kw)
    if res.returncode:
        raise SystemExit(f"{Path(str(argv[0])).name} failed: {(res.stderr + res.stdout)[-3000:]}")


def binutil(name: str) -> Path:
    return LINKS / "binutils" / f"mips-ps2-decompals-{name}"


def assembler() -> list:
    """SN's asn64: its native companion on Apple silicon (the original under wibo stalled there), else under wibo."""
    sn = LINKS / "sn"
    if platform.machine() == "arm64" and (sn / "asn64-native").is_file():
        return [sn / "asn64-native", sn / "asn64.exe"]
    return [LINKS / "wibo" / "wibo", sn / "asn64.exe"]


def compile_c(source: str, obj: str) -> None:
    """One C file to the ELF object the linker takes. Paths stay relative: asn64 reads a leading / as a switch."""
    base = Path(obj).with_suffix("")
    base.parent.mkdir(parents=True, exist_ok=True)
    egcs = LINKS / "egcs"
    run([egcs / "gcc", f"-B{egcs}/", "-S", *CFLAGS, "-o", f"{base}.egcs.s", source])
    run([sys.executable, "-B", "tools/sn_fixup.py", f"{base}.egcs.s", f"{base}.sn.s"])
    run([*assembler(), "-q", "-G0", "-o", f"{base}.sn.obj", f"{base}.sn.s"])
    run([sys.executable, "-B", "tools/lnk2elf.py", f"{base}.sn.obj", obj])


def assemble(source: str) -> None:
    obj = Path("build") / Path(source).with_suffix(".o")
    obj.parent.mkdir(parents=True, exist_ok=True)
    run([binutil("as"), "-EB", "-march=vr4300", "-mabi=32", "-G0", "-I", "include", "--no-pad-sections",
         "-o", obj, source])


def blob(source: str) -> None:
    obj = Path("build") / Path(source).with_suffix(".o")
    obj.parent.mkdir(parents=True, exist_ok=True)
    run([binutil("objcopy"), "-I", "binary", "-O", "elf32-bigmips", "-B", "mips", source, obj])


def sources() -> list[str]:
    return sorted(Path(p).as_posix() for p in glob.glob("src/**/*.c", recursive=True))


def build_rom(jobs: int) -> bool:
    """Every object, linked: whether the image is the user's ROM."""
    if not Path("asm").is_dir():
        run([sys.executable, "-m", "splat", "split", YAML])
    asm = [p for p in glob.glob("asm/**/*.s", recursive=True) if not p.startswith("asm/nonmatchings/")]
    with concurrent.futures.ThreadPoolExecutor(max(1, jobs)) as pool:
        list(pool.map(lambda s: compile_c(s, f"build/{s[:-2]}.o"), sources()))
        list(pool.map(assemble, asm))
        list(pool.map(blob, glob.glob("assets/**/*.bin", recursive=True)))
    scripts = [word for script in LINKER_SCRIPTS for word in ("-T", script)]
    run([binutil("ld"), *scripts, "--no-check-sections", "-o", "build/roadrash64.elf"])
    run([binutil("objcopy"), "-O", "binary", "build/roadrash64.elf", "build/roadrash64.z64"])
    return Path("build/roadrash64.z64").read_bytes() == Path(ROM).read_bytes()


def plan(jobs: int) -> None:
    same = build_rom(jobs)
    if not same and not PLAN.is_file():
        raise SystemExit("The repository's build is not your ROM's bytes, so there is nothing to measure against.")
    units = []
    for source in sources():
        name = source[:-2]
        if same:
            (EXPECTED / f"{name}.o").parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f"build/{name}.o", EXPECTED / f"{name}.o")
        if (EXPECTED / f"{name}.o").is_file():
            units.append({"name": name, "source": source})
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps({"units": units}, indent=1), encoding="utf-8")
    print(f"{len(units)} source files; the built ROM is " + ("your ROM, byte for byte" if same else
          "not your ROM: measuring against the last build that was"))


def main() -> int:
    if sys.argv[1] == "plan":
        plan(int(sys.argv[2]))
    else:
        compile_c(sys.argv[2], sys.argv[3])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
