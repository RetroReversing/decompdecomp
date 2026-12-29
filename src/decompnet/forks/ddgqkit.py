"""TK22-26/donald-duck-goin-quackers-decomp's layout (Donald Duck: Goin' Quackers, N64): one C file for each function,
each with its own compiler and settings in `matching/units/*.json`, built by the repository's own Python.

Its setup downloads Linux compilers, so `ddgq_check.py` writes a `GNUmakefile` that compiles each file with the app's
KMC GCC and IDO instead, then links every object alone with the repository's own linker scripts and compares it with
the user's ROM. Only the identical ones are units, their objects kept as the targets. A few functions match only when
compiled together with their neighbours in one file; they have no unit."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

MARKERS = ("matching/build.py", "matching/units.py", "matching/config/toolchain.json")
ROM = "roms/ddgq.us.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
BUILD = "build/dd"
EXPECTED = ".decomp-wtf/expected"
LEDGER = f"{BUILD}/verified.json"
CHECK = Path(__file__).with_name("ddgq_check.py")
PACKS = {"kmc": "gcc-2.7.2-kmc", "ido53": "ido-5.3", "ido71": "ido-7.1"}
_BINUTILS = ("as", "ld", "objcopy", "objdump", "nm", "readelf")


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def sha1(root: Path) -> str | None:
    """The USA cartridge's SHA-1, as the README's table names it."""
    found = re.search(r"\|[^|\n]*\bUSA\b[^\n]*?`roms/ddgq\.us\.z64`[^\n]*?`([0-9a-f]{40})`", _text(root / "README.md"))
    return found[1] if found else None


def detect(root: Path) -> bool:
    return all((root / name).is_file() for name in MARKERS) and sha1(root) is not None


def needs(root: Path) -> dict:
    return {"what": "your Donald Duck: Goin' Quackers (USA) N64 ROM", "path": ROM, "sha1": sha1(root), "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order."}


def prepare(root: Path, log=print, install=None, folder=None) -> bool:
    if not detect(root):
        return False
    from .. import toolchains

    if " " in str(root.resolve()):
        raise ValueError("This project's build can't run from a folder with a space in its path.")
    target = root / MAKEFILE
    if target.exists() and not _text(target).startswith("# Written by decompdecomp"):
        raise ValueError(f"The repository has its own {MAKEFILE}; follow its README.")
    install = install or (lambda tid: toolchains.install(tid, log=log))
    folder = folder or (lambda tid: toolchains.root() / tid)
    links = root / LINKS
    shutil.rmtree(links, ignore_errors=True)  # (links and our own linker wrapper only)
    (links / "cross").mkdir(parents=True)
    for name, tid in PACKS.items():
        install(tid)
        (links / name).symlink_to(folder(tid))
    install("binutils-mips")
    binutils = folder("binutils-mips")
    for tool in _BINUTILS:
        if tool != "ld":
            (links / "cross" / f"mips-linux-gnu-{tool}").symlink_to(binutils / f"mips-ps2-decompals-{tool}")
    # The repository asks for Linux's emulation name; these binutils call the same big-endian MIPS layout ebmip.
    wrapper = links / "cross" / "mips-linux-gnu-ld"
    wrapper.write_text("#!/bin/sh\nn=$#\nwhile [ $n -gt 0 ]; do\n  a=$1; shift; [ \"$a\" = elf32btsmip ] && "
                       "a=elf32ebmip; set -- \"$@\" \"$a\"; n=$((n-1))\ndone\n"
                       f"exec '{binutils / 'mips-ps2-decompals-ld'}' \"$@\"\n", encoding="utf-8")
    wrapper.chmod(0o755)
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", "/roms/", "/build/", "/.decomp-wtf/")
                   if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    check = [sys.executable, "-B", str(CHECK)]
    return [[*check, "plan"], ["make", f"-j{jobs}", "objects"], [*check, "verify"]]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from objects the check has just found identical to the ROM."""
    ledger = root / LEDGER
    try:
        verified = json.loads(ledger.read_text(encoding="utf-8"))
        checked = ledger.stat().st_mtime_ns
    except (OSError, ValueError):
        raise ValueError("The check against your ROM did not run.") from None
    if verified["different"]:
        raise ValueError(f"{len(verified['different'])} files do not match your ROM")
    newer = [p for folder in ("matching/src", "matching/include") for p in (root / folder).rglob("*")
             if p.suffix in (".c", ".h") and p.stat().st_mtime_ns > checked]
    if newer:
        raise ValueError(f"{newer[0].name} changed after the check: run setup again.")
    listed = []
    for rel in verified["matched"]:
        if not re.fullmatch(r"matching/src/[\w./-]+\.c", rel) or ".." in rel.split("/"):
            continue
        name = rel[len("matching/src/"):-2]
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / BUILD / f"{rel[:-2]}.o", target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"{BUILD}/{rel[:-2]}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    if not listed:
        raise ValueError("The check found no matching files.")
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    if verified["together"]:
        log(f"{len(verified['together'])} functions match only when compiled with their neighbours: no unit for them")
    log(f"your ROM's code in {len(listed)} source files to measure")
    return True
