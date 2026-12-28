"""jeff-strutb/brally's Top Gear Rally (N64) decompilation: `src/tgrally/` compiled with IDO 5.3, graded function by
function against the ROM by the repository's own `tools/tgrally/n64build.py`. (Its other half, Boss Rally for PC, needs
the user's own game disc and Visual C++ 5.0, and is not set up.)

There is no linked ROM, no objdiff.json and no target object, so a `GNUmakefile` compiles each file with the same flags
as the grader. Only when the grader finds every function identical to the ROM are those objects, which then are the
game's code, kept as the targets."""

from __future__ import annotations

import csv
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

SOURCES = "src/tgrally"
GRADER = "tools/tgrally/n64build.py"
REGION = "tools/tgrally/region.py"
ROM = "reference/tgrally/Top Gear Rally (USA).z64"
LEDGER = "build/tgrally/n64/verify.csv"
MAKEFILE = "GNUmakefile"
IDO = ".decomp-wtf/ido53"
BUILD = "build/dd"
EXPECTED = ".decomp-wtf/expected"
_MARK = "# Written by decompdecomp"


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def sha1(root: Path) -> str | None:
    """The USA ROM's SHA-1, as the repository's region table names it."""
    found = re.search(r"'usa': dict\(.{0,200}?sha1='([0-9a-f]{40})'", _text(root / REGION), re.S)
    return found[1] if found else None


def detect(root: Path) -> bool:
    return (root / GRADER).is_file() and (root / SOURCES).is_dir() and sha1(root) is not None


def needs(root: Path) -> dict:
    return {"what": "your Top Gear Rally (USA) N64 ROM", "path": ROM, "sha1": sha1(root), "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order. This sets up the N64 game only: "
                    "the repository's Boss Rally (PC) half needs its own game disc and Visual C++ 5.0."}


def _flags(source: str) -> list[str]:
    """The grader's own flags (n64build.cflags_for): a `n64-cflags:` line in a file's first lines, else -O2."""
    own = re.search(r"n64-cflags:\s*([^*]+)\*/", "\n".join(source.split("\n")[:40]))
    extra = own[1].split() if own else ["-O2"]
    base = ["-c", "-mips2", "-non_shared", "-G", "0", "-w", "-Xfullwarn", "-Wab,-r4300_mul",
            "-DTGR_REGION_USA", f"-I{SOURCES}/include"]
    if "-mips3" in extra:
        base.remove("-mips2")
    return base + extra


def makefile(root: Path) -> str:
    lines = [f"{_MARK} (forks/tgrkit.py): the grader's IDO compile, one object for each source.",
             f"IDO_CC := {IDO}/cc", "", ".PHONY: verify objects",
             "verify:",
             f"\tTGR_REGION=usa TGR_CC=$(abspath $(IDO_CC)) {shlex.quote(sys.executable)} {GRADER} > /dev/null", ""]
    objects = []
    for path in sorted((root / SOURCES).rglob("*.c")):
        rel = path.relative_to(root).as_posix()
        if not re.fullmatch(r"[\w./-]+", rel):
            continue
        flags = _flags(_text(path))
        if not all(re.fullmatch(r"[\w./,=+-]+", flag) for flag in flags):  # (the flags come from the repository)
            continue
        target = f"{BUILD}/{rel[:-2]}.o"
        objects.append(target)
        lines += [f"{target}: {rel}", "\t@mkdir -p $(dir $@)", f"\t$(IDO_CC) {' '.join(flags)} -o $@ $<", ""]
    lines += ["objects: " + " ".join(objects), ""]
    return "\n".join(lines)


def prepare(root: Path, log=print, install=None, folder=None) -> bool:
    if not detect(root):
        return False
    from .. import toolchains

    target = root / MAKEFILE
    if target.exists() and not _text(target).startswith(_MARK):
        raise ValueError(f"The repository has its own {MAKEFILE}; follow its README.")
    (install or (lambda tid: toolchains.install(tid, log=log)))("ido-5.3")
    installed = (folder or (lambda tid: toolchains.root() / tid))("ido-5.3")
    links = root / IDO
    shutil.rmtree(links, ignore_errors=True)  # (links only)
    links.mkdir(parents=True)
    for file in installed.iterdir():
        (links / file.name).symlink_to(file)
    target.write_text(makefile(root), encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", "/reference/", "/build/", "/.decomp-wtf/")
                   if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    return [["make", "verify"], ["make", f"-j{jobs}", "objects"]]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from sources the grader has just found identical to the ROM."""
    ledger = root / LEDGER
    try:
        with ledger.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    except OSError:
        rows = []
    off = [r for r in rows if r.get("status") != "EXACT"]
    if not rows or off:
        raise ValueError(f"{len(off)} functions do not match your ROM" if off else "The repository's check did not run.")
    graded = ledger.stat().st_mtime_ns
    newer = [p for p in (root / SOURCES).rglob("*") if p.suffix in (".c", ".h", ".s") and p.stat().st_mtime_ns > graded]
    if newer:
        raise ValueError(f"{newer[0].name} changed after the check: run setup again.")
    found = []
    for rel in sorted({r["file"] for r in rows if r["file"].endswith(".c")}):
        if not re.fullmatch(rf"{SOURCES}/[\w./-]+", rel) or ".." in rel.split("/"):
            continue
        base = root / BUILD / f"{rel[:-2]}.o"
        if not base.is_file() or base.stat().st_mtime_ns < (root / rel).stat().st_mtime_ns:
            raise ValueError(f"There is no current object for {rel}: run setup again.")
        found.append((rel, base))
    listed = []
    for rel, base in found:
        name = rel[len(SOURCES) + 1:-2]
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base, target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"{BUILD}/{rel[:-2]}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"every function matches your ROM: {len(listed)} source files to measure")
    return True
