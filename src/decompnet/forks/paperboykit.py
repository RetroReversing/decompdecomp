"""harvestwhisperer/paperboy-n64-decomp's layout (Paperboy, N64): SN GCC 2.8.1 compiles the game's C++ and C, libgultra
is built from the ultralib submodule, and `make` checks the ROM it links. It is the Hercules layout's sibling
(forks/herculeskit.py): a `GNUmakefile` points it at the app's compilers, `hercules_setup.py` takes libmus and n_audio
from your other projects, and its objects become targets once the built ROM is identical to yours."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

from .herculeskit import _MARK, _text, cross_tools

ROM = "baserom.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
EXPECTED = ".decomp-wtf/expected"
BUILT = "build/us/paperboy.us.z64"
SETUP = Path(__file__).with_name("hercules_setup.py")


def sha1(root: Path) -> str | None:
    found = re.search(r"\|\s*`us`\s*\|\s*`baserom\.z64`\s*\|\s*`([0-9a-f]{40})`", _text(root / "README.md"))
    return found[1] if found else None


def detect(root: Path) -> bool:
    makefile = _text(root / "Makefile")
    return ("gcc-2.8.1-sn/cc1pln64.exe" in makefile and "paperboy.$(VERSION)" in makefile
            and (root / "tools/setup/setup_libmus.py").is_file() and sha1(root) is not None)


def needs(root: Path) -> dict:
    return {"what": "your Paperboy (USA) N64 ROM", "path": ROM, "sha1": sha1(root), "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order. Its sound libraries (libmus, "
            "n_audio) are taken from your other projects that have them."}


def makefile(root: Path) -> str:
    links = (root / LINKS).resolve()
    wibo = f"{LINKS}/wibo/wibo tools/sn/gcc-2.8.1-sn"
    return "\n".join([
        f"{_MARK} (forks/paperboykit.py): the app's compilers for the project's own Makefile.",
        # (before the include: the Makefile works some of these out as it is read)
        f"CROSS := {LINKS}/cross/mips-linux-gnu-",
        f"PYTHON := {shlex.quote(sys.executable)}",
        f"SPLAT := {shlex.quote(sys.executable)} -m splat",
        "include Makefile",
        f"CC1 := {wibo}/cc1n64.exe",
        f"CC1PL := {wibo}/cc1pln64.exe",
        "export PYTHONDONTWRITEBYTECODE := 1",
        f"export PATH := {links}/cross:$(PATH)", ""])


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
    for tid in ("sn-n64-281", "sn-n64-cxx", "wibo", "binutils-mips", "gcc-2.7.2-kmc", "ido-5.3"):
        install(tid)
    links = root / LINKS
    shutil.rmtree(links, ignore_errors=True)  # (links and our own wrappers only)
    cross_tools(links, folder("wibo"), folder("binutils-mips"))
    sn = root / "tools" / "sn" / "gcc-2.8.1-sn"
    sn.mkdir(parents=True, exist_ok=True)
    for name, tid in (("cc1n64.exe", "sn-n64-281"), ("cc1pln64.exe", "sn-n64-cxx")):
        (sn / name).unlink(missing_ok=True)
        (sn / name).symlink_to(folder(tid) / name)
    target.write_text(makefile(root), encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", f"/{ROM}", "/build/", "/asm/", "/assets/",
                                     "/research/", "/.decomp-wtf/", "/tools/sn/", "/lib/libmus/src/",
                                     "/lib/n_audio/src/")
                   if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    cross = (root / LINKS / "cross").resolve()
    return [["git", "submodule", "update", "--init", "ultralib"],
            [sys.executable, "-B", str(SETUP)],
            ["make", "-C", "ultralib", "VERSION=J", "TARGET=libgultra_rom", "MODERN_LD=1", "COMPARE=0",
             f"CROSS={cross}/mips-linux-gnu-", f"-j{jobs}"],
            ["make", "split"],
            ["make", f"-j{jobs}"]]


def sources(root: Path) -> list[str]:
    found = [p for where in (root / "src", root / "lib") for p in where.rglob("*") if p.suffix in (".c", ".cpp")]
    rels = sorted(p.relative_to(root).as_posix() for p in found)
    return [rel for rel in rels if re.fullmatch(r"[\w./-]+", rel)]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from a build that reproduced the user's ROM."""
    built = root / BUILT
    if not built.is_file() or hashlib.sha1(built.read_bytes()).hexdigest() != sha1(root):
        raise ValueError("The build did not reproduce your ROM, so it can't be used to measure matches.")
    linked = built.stat().st_mtime_ns
    found = [(rel, rel.rsplit(".", 1)[0]) for rel in sources(root)]
    found = [(rel, name) for rel, name in found if (root / "build/us" / f"{name}.o").is_file()]
    for rel, name in found:
        base = root / "build/us" / f"{name}.o"
        if base.stat().st_mtime_ns > linked or (root / rel).stat().st_mtime_ns > base.stat().st_mtime_ns:
            raise ValueError(f"{rel} changed after the ROM was linked: run setup again.")
    listed = []
    for rel, name in found:
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / "build/us" / f"{name}.o", target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"build/us/{name}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    if not listed:
        raise ValueError("There are no C or C++ files to measure.")
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"the built ROM is identical to yours: {len(listed)} source files to measure")
    return True
