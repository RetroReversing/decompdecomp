"""MIPSpro 7.2.1's C++ front end in front of IDO 7.1's optimizer, code generator and assembler (mipspro-7.2.1-ncc).

SGI's `edgcpfe` of March 1998 (EDG 2.29) makes a jump table from four cases and keeps one address for each member
array, which no IDO 7.1 front end does (docs/learnings/finding/ido-second-base-of-one-symbol-masked-zero-index.md).
It runs as the local native companion, an arm64 static recompile; the command lines are its `ncc721.sh`, the
phases and flags of IDO 7.1's `NCC -O2 -mips2` with only the front end swapped.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def options(flags: list[str]) -> tuple[list[str], str, str, str, list[str]]:
    """Split a project's IDO flags into the front end's (-D, -U, -I), the optimisation level, the ISA, -G and as1's."""
    front: list[str] = []
    level, isa, small, assembler = "-O2", "2", "0", []
    rest = iter(flags)
    for flag in rest:
        if flag.startswith(("-D", "-U", "-I")):
            front.append(flag)
        elif flag in ("-O0", "-O1", "-O2", "-O3"):
            level = flag
        elif flag in ("-mips1", "-mips2", "-mips3"):
            isa = flag[-1]
        elif flag == "-G":
            small = next(rest, "0")
        elif flag == "-woff":
            next(rest, None)
        elif flag == "-Wab,-r4300_mul":
            # the NCC driver hands it to as1 twice
            assembler = ["-r4300_mul", "-r4300_mul"]
        elif flag not in ("-non_shared", "-Xcpluscomm", "-32", "-c"):
            raise ValueError(f"MIPSpro 7.2.1 with IDO 7.1's back end does not take the flag {flag}.")
    if level == "-O3":
        raise ValueError("MIPSpro 7.2.1 with IDO 7.1's back end has no -O3: use -O2.")
    return front, level, isa, small, assembler


def compile_one(front_end: Path, back_end: Path, source: Path, output: Path, include: Path, flags: list[str]) -> None:
    front, level, isa, small, assembler = options(flags)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        stem = Path(work) / "unit"
        ucode, symbols, templates, optimised, listing, binasm, gt = (
            f"{stem}.{end}" for end in ("B", "S", "ii", "O", "os", "G", "gt"))
        defines = [
            "-D_MIPS_FPSET=16", f"-D_MIPS_ISA={isa}", "-D_ABIO32=1", "-D_MIPS_SIM=_ABIO32", "-D_MIPS_SZINT=32",
            "-D_MIPS_SZLONG=32", "-D_MIPS_SZPTR=32", "-YE", "-D__EXTENSIONS__", "-D_LANGUAGE_C_PLUS_PLUS=1",
            "-D__cplusplus=1", "-D__ANSI_CPP__=1", "-D__INLINE_INTRINSICS", "-Dsgi", "-D__sgi", "-Dunix", "-Dmips",
            "-Dhost_mips", "-D__unix", "-D__host_mips", "-D_SVR4_SOURCE", "-D_MODERN_C", "-D_SGI_SOURCE",
            "-D__DSO__", "-DSYSTYPE_SVR4", "-D_SYSTYPE_SVR4", "-D_LONGLONG", f"-D__mips={isa}", "-D_MIPSEB",
            "-DMIPSEB", "-D__STDC__=1"]
        argv = [str(front_end), *defines, *front, "-I" + str(include.resolve()), "-I" + str(source.resolve().parent),
                "-O", "-b", "-Zz", "-ZO", f"-ZS{symbols}", "-Qn", "-u", f"-YN{output.name}", f"-YO{templates}",
                "-YG0", "-Zg0", str(source.resolve())]
        with open(ucode, "wb") as stream:
            found = subprocess.run(argv, stdout=stream, stderr=subprocess.PIPE, timeout=60)
        if found.returncode or not Path(ucode).stat().st_size or not Path(symbols).is_file():
            sys.stderr.buffer.write(found.stderr)
            raise ValueError("MIPSpro 7.2.1's front end did not compile it.")
        isa_flags = [f"-mips{isa}", "-EB", "-g0"]
        if level in ("-O0", "-O1"):
            optimised = ucode
        else:
            subprocess.run([str(back_end / "uopt"), "-G", small, *isa_flags, level, ucode, optimised, "-t", symbols,
                            listing], stdout=subprocess.DEVNULL, check=True, timeout=60)
        subprocess.run([str(back_end / "ugen"), "-G", small, *isa_flags, level, optimised, "-o", binasm, "-t", symbols,
                        "-temp", gt], stdout=subprocess.DEVNULL, check=True, timeout=60)
        subprocess.run([str(back_end / "as1"), "-t5_ll_sc_bug", "-elf", "-G", small, "-p0", *assembler, *isa_flags,
                        level, binasm, "-o", str(output), "-t", symbols], stdout=subprocess.DEVNULL, check=True,
                       timeout=60)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--front-end", required=True, type=Path)
    parser.add_argument("--back-end", required=True, type=Path)
    for name in ("source", "output", "include"):
        parser.add_argument(name, type=Path)
    parser.add_argument("flags", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        compile_one(args.front_end, args.back_end, args.source, args.output, args.include, args.flags)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"MIPSpro 7.2.1 compilation failed: {error}\n")


if __name__ == "__main__":
    main()
