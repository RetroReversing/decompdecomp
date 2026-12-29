"""harvestwhisperer/hercules-n64-decomp's layout (Hercules: The Legendary Journeys, N64): SN GCC 2.7.2 compiles the
game and libraries, libgultra is built from the ultralib submodule, and `make` checks the ROM it links.

Its setup downloads compilers, so a `GNUmakefile` points its Makefile at the app's SN GCC, KMC GCC and binutils
instead. libmus is proprietary and not in the repository: `hercules_setup.py` takes it from another of your projects
that has it, file by file, only where the repository's own checksums agree. Once the built ROM is identical to the
user's, its objects are the game's code and are kept as the targets."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

ROM = "baserom.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
EXPECTED = ".decomp-wtf/expected"
BUILT = "build/us/hercules.us.z64"
_MARK = "# Written by decompdecomp"
SETUP = Path(__file__).with_name("hercules_setup.py")
_BINUTILS = ("ld", "objdump", "ar", "ranlib", "nm", "strip", "readelf")


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def sha1(root: Path) -> str | None:
    found = re.search(r"\|\s*US retail\s*\|\s*`baserom\.z64`\s*\|\s*`([0-9a-f]{40})`", _text(root / "README.md"))
    return found[1] if found else None


def detect(root: Path) -> bool:
    makefile = _text(root / "Makefile")
    return ("gcc-2.7.2-sn0001/cc1n64.exe" in makefile and "hercules.$(VERSION)" in makefile
            and (root / "tools/setup/setup_libmus.py").is_file() and sha1(root) is not None)


def needs(root: Path) -> dict:
    return {"what": "your Hercules: The Legendary Journeys (USA) N64 ROM", "path": ROM, "sha1": sha1(root),
            "auto": True, "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order. The sound "
            "library it needs (libmus) is taken from another of your projects that has it."}


def makefile(root: Path) -> str:
    links = (root / LINKS).resolve()
    return "\n".join([
        f"{_MARK} (forks/herculeskit.py): the app's compilers for the project's own Makefile.",
        # (before the include: the Makefile works some of these out as it is read)
        f"CROSS := {LINKS}/cross/mips-linux-gnu-",
        f"PYTHON := {shlex.quote(sys.executable)}",
        f"SPLAT := {shlex.quote(sys.executable)} -m splat",
        "include Makefile",
        f"CC1 := {LINKS}/wibo/wibo tools/sn/gcc-2.7.2-sn0001/cc1n64.exe",
        "export PYTHONDONTWRITEBYTECODE := 1",
        f"export PATH := {links}/cross:$(PATH)", ""])


def _wrapper(path: Path, tool: Path, swap: tuple[str, str] | None = None, first: str = "") -> None:
    lines = ["#!/bin/sh"]
    if swap:
        lines += ["n=$#", "while [ $n -gt 0 ]; do", f"  a=$1; shift; [ \"$a\" = {swap[0]} ] && a={swap[1]}",
                  "  set -- \"$@\" \"$a\"; n=$((n-1))", "done"]
    lines.append(f"exec {shlex.quote(str(tool))} {first}\"$@\"")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o755)


def cross_tools(links: Path, wibo: Path, binutils: Path) -> None:
    """wibo and the Linux names the makefiles call, in `links`."""
    cross = links / "cross"
    cross.mkdir(parents=True)
    (links / "wibo").symlink_to(wibo)
    for tool in _BINUTILS:
        (cross / f"mips-linux-gnu-{tool}").symlink_to(binutils / f"mips-ps2-decompals-{tool}")
    # What differs from Linux's binutils: the 32-bit ABI is the default there, and the format's name.
    _wrapper(cross / "mips-linux-gnu-as", binutils / "mips-ps2-decompals-as", first="-mabi=32 ")
    _wrapper(cross / "mips-linux-gnu-objcopy", binutils / "mips-ps2-decompals-objcopy",
             swap=("elf32-tradbigmips", "elf32-bigmips"))
    cpp = cross / "mips-linux-gnu-cpp"
    cpp.write_text("#!/bin/sh\nexec /usr/bin/clang -E -x c -Wno-everything \"$@\"\n", encoding="utf-8")
    cpp.chmod(0o755)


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
    for tid in ("sn-n64-272-0001", "wibo", "binutils-mips", "gcc-2.7.2-kmc", "ido-5.3"):
        install(tid)
    links = root / LINKS
    shutil.rmtree(links, ignore_errors=True)  # (links and our own wrappers only)
    cross_tools(links, folder("wibo"), folder("binutils-mips"))
    sn = root / "tools" / "sn" / "gcc-2.7.2-sn0001"
    sn.parent.mkdir(parents=True, exist_ok=True)
    if sn.is_symlink():
        sn.unlink()
    if not sn.exists():
        sn.symlink_to(folder("sn-n64-272-0001"))
    target.write_text(makefile(root), encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", f"/{ROM}", "/build/", "/asm/", "/assets/",
                                     "/.decomp-wtf/", "/tools/sn/", "/lib/libmus/src/")
                   if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    cross = (root / LINKS / "cross").resolve()
    return [["git", "submodule", "update", "--init", "ultralib"],
            [sys.executable, "-B", str(SETUP)],
            ["make", "-C", "ultralib", "VERSION=I", "TARGET=libgultra", "MODERN_LD=1",
             f"CROSS={cross}/mips-linux-gnu-", f"-j{jobs}"],
            ["make", "split"],
            # (the Makefile lists the objects from a file this makes: made first, the next run sees them all)
            ["make", "build/us/hercules.us.ld"],
            ["make", f"-j{jobs}"]]


def sources(root: Path) -> list[str]:
    found = sorted((root / "src").rglob("*.c")) + sorted((root / "lib").glob("*/src/**/*.c"))
    rels = [p.relative_to(root).as_posix() for p in found]
    return [rel for rel in rels if re.fullmatch(r"[\w./-]+", rel)]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from a build that reproduced the user's ROM."""
    built = root / BUILT
    if not built.is_file() or hashlib.sha1(built.read_bytes()).hexdigest() != sha1(root):
        raise ValueError("The build did not reproduce your ROM, so it can't be used to measure matches.")
    linked = built.stat().st_mtime_ns
    found = [(rel, root / "build/us" / f"{rel[:-2]}.o") for rel in sources(root)]
    found = [(rel, base) for rel, base in found if base.is_file()]  # (a file only other releases link)
    for rel, base in found:
        if base.stat().st_mtime_ns > linked or (root / rel).stat().st_mtime_ns > base.stat().st_mtime_ns:
            raise ValueError(f"{rel} changed after the ROM was linked: run setup again.")
    listed = []
    for rel, base in found:
        name = rel[:-2]
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base, target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"build/us/{name}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    if not listed:
        raise ValueError("There are no C files to measure.")
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"the built ROM is identical to yours: {len(listed)} source files to measure")
    return True
