"""N64 splat decompilations that compile with KMC GCC and then assemble with the original KMC `as`
(groovyguy99/earthwormjim3d-n64-decomp): the repository ships Linux builds of both and runs in Docker.

A `GNUmakefile` points the project's own Makefile at the app's KMC GCC and binutils; the repository's files are left
as they are. There is no objdiff.json and there are no target objects, so both come from the build: only when the
linked ROM is the user's own, byte for byte, are its objects, which then are the game's code, kept as the targets."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

PREP = "tools/kmcprep.py"
ROM = "baserom.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
EXPECTED = ".decomp-wtf/expected"
_MARK = "# Written by decompdecomp"
_SUM = re.compile(r"^([0-9a-f]{40})\s+\*?build/([\w.-]+)\.z64\s*$", re.M)
_BINUTILS = ("as", "ld", "objcopy", "nm")


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def checksum(root: Path) -> tuple[str, str] | None:
    """(SHA-1, name) of the ROM the build makes, from the repository's own `<name>.sha1`."""
    for path in sorted(root.glob("*.sha1")):
        found = _SUM.search(_text(path))
        if found and found[2] == path.stem:
            return found[1], found[2]
    return None


def detect(root: Path) -> bool:
    makefile = _text(root / "Makefile")
    named = checksum(root)
    return bool(named) and (root / PREP).is_file() and "KMCAS" in makefile and (root / f"{named[1]}.yaml").is_file()


def needs(root: Path) -> dict:
    return {"what": "your N64 ROM of this game", "path": ROM, "sha1": checksum(root)[0], "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order."}


def sources(root: Path) -> list[str]:
    rels = [p.relative_to(root).as_posix() for p in sorted((root / "src").rglob("*.c"))]
    return [rel for rel in rels if re.fullmatch(r"[\w./-]+", rel)]


def makefile(root: Path) -> str:
    return "\n".join([
        f"{_MARK} (forks/kmcsplatkit.py): the app's compilers for the project's own Makefile.",
        "include Makefile",
        f"CC_DIR := {LINKS}/kmc",
        "CC := $(CC_DIR)/gcc",
        "KMCAS := $(CC_DIR)/as",
        f"CROSS := {LINKS}/cross/mips-linux-gnu-",
        "AS := $(CROSS)as",
        "LD := $(CROSS)ld",
        "OBJCOPY := $(CROSS)objcopy",
        f"PYTHON := {shlex.quote(sys.executable)}",
        "export PYTHONDONTWRITEBYTECODE := 1",
        f"export PATH := {(root / LINKS / 'cross').resolve()}:$(PATH)", ""])


def prepare(root: Path, log=print, install=None, folder=None) -> bool:
    if not detect(root):
        return False
    from .. import toolchains

    if " " in str(root.resolve()):
        raise ValueError("This project's build can't run from a folder with a space in its path.")
    target = root / MAKEFILE
    if target.exists() and not _text(target).startswith(_MARK):
        raise ValueError(f"The repository has its own {MAKEFILE}; follow its README.")
    install = install or (lambda tid: toolchains.install(tid, log=log))
    folder = folder or (lambda tid: toolchains.root() / tid)
    base = root / LINKS
    shutil.rmtree(base, ignore_errors=True)  # (links only)
    (base / "cross").mkdir(parents=True)
    for tid in ("gcc-2.7.2-kmc", "binutils-mips"):
        install(tid)
    (base / "kmc").symlink_to(folder("gcc-2.7.2-kmc"))
    for tool in _BINUTILS:
        (base / "cross" / f"mips-linux-gnu-{tool}").symlink_to(folder("binutils-mips") / f"mips-ps2-decompals-{tool}")
    target.write_text(makefile(root), encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", f"/{ROM}", "/build/", "/asm/", "/assets/",
                                     "/.splat_cache", "/.decomp-wtf/") if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    return [["make", "setup"], ["make", f"-j{jobs}", "check"]]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from a build that reproduced the user's ROM."""
    named = checksum(root)
    built = root / "build" / f"{named[1]}.z64" if named else None
    if built is None or not built.is_file() or hashlib.sha1(built.read_bytes()).hexdigest() != named[0]:
        raise ValueError("The build did not reproduce your ROM, so it can't be used to measure matches.")
    linked = built.stat().st_mtime_ns
    found = [(rel, root / "build" / f"{rel[:-2]}.o") for rel in sources(root)]
    for rel, base in found:
        if not base.is_file():
            raise ValueError(f"The build made no object for {rel}.")
        if base.stat().st_mtime_ns > linked or (root / rel).stat().st_mtime_ns > base.stat().st_mtime_ns:
            raise ValueError(f"{rel} changed after the ROM was linked: run setup again.")
    listed = []
    for rel, base in found:
        name = rel[4:-2]
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base, target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"build/{rel[:-2]}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    if not listed:
        raise ValueError("There are no C files to measure.")
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"the built ROM is identical to yours: {len(listed)} source files to measure")
    return True
