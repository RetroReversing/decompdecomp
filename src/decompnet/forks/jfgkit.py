"""TK22-26/jet-force-gemini-decomp's layout (Jet Force Gemini, N64): IDO 5.3 compiles it, and `make us` checks the ROM
it links.

Its setup downloads a Linux IDO, so a `GNUmakefile` points its Makefile at the app's IDO and binutils instead. The SDK
sources it needs are not in the repository: its own `tools/import_sdk.py` installs them from a checkout you have. Once
the built ROM is identical to the user's, its objects are the game's code and are kept as the targets."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

from .herculeskit import _MARK, _text, cross_tools

ROM = "baseroms/baserom.us.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
EXPECTED = ".decomp-wtf/expected"
BUILT = "build/jfg.us.z64"
LD_SCRIPT = "ver/jfg.us.ld"
MANIFEST = "tools/sdk_inputs.json"


def sha1(root: Path) -> str | None:
    found = re.search(r"\|\s*USA\s*\|\s*`baseroms/baserom\.us\.z64`\s*\|\s*`([0-9a-f]{40})`", _text(root / "README.md"))
    return found[1] if found else None


def detect(root: Path) -> bool:
    return ((root / MANIFEST).is_file() and (root / "tools/import_sdk.py").is_file()
            and "build/jfg.us" in _text(root / "Makefile") and sha1(root) is not None)


def needs(root: Path) -> dict:
    return {"what": "your Jet Force Gemini (USA) N64 ROM", "path": ROM, "sha1": sha1(root), "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order. First install the SDK sources "
            "with the repository's `python3 tools/import_sdk.py <a Jet-Force-Gemini checkout>`."}


def missing_sdk(root: Path) -> list[str]:
    try:
        files = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError) as error:
        raise ValueError(f"{MANIFEST} can't be read: {error}") from error
    return [name for name in files if not (root / name).is_file()]


def makefile(root: Path) -> str:
    links = (root / LINKS).resolve()
    return "\n".join([
        f"{_MARK} (forks/jfgkit.py): the app's compiler for the project's own Makefile.",
        "include Makefile",
        f"CC := {LINKS}/ido/cc",
        f"PYTHON := {shlex.quote(sys.executable)}",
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
    absent = missing_sdk(root)
    if absent:
        raise ValueError(f"{len(absent)} SDK files are not installed (the first: {absent[0]}). In {root}, run "
                         "`python3 tools/import_sdk.py <a Jet-Force-Gemini checkout>`, then set up again.")
    install = install or (lambda tid: toolchains.install(tid, log=log))
    folder = folder or (lambda tid: toolchains.root() / tid)
    for tid in ("ido-5.3", "wibo", "binutils-mips"):
        install(tid)
    links = root / LINKS
    shutil.rmtree(links, ignore_errors=True)  # (links and our own wrappers only)
    cross_tools(links, folder("wibo"), folder("binutils-mips"))
    (links / "ido").symlink_to(folder("ido-5.3"))
    target.write_text(makefile(root), encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", "/baseroms/", "/build/", "/.decomp-wtf/")
                   if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    return [["make", f"-j{jobs}", "us"]]


def sources(root: Path) -> list[str]:
    """The C files the US link script names."""
    linked = re.findall(r"build/((?:src|libultra)/[\w./-]+\.c)\.o", _text(root / LD_SCRIPT))
    return sorted({rel for rel in linked if (root / rel).is_file()})


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from a build that reproduced the user's ROM."""
    built = root / BUILT
    if not built.is_file() or hashlib.sha1(built.read_bytes()).hexdigest() != sha1(root):
        raise ValueError("The build did not reproduce your ROM, so it can't be used to measure matches.")
    linked = built.stat().st_mtime_ns
    found = [rel for rel in sources(root) if (root / "build" / f"{rel}.o").is_file()]
    for rel in found:
        base = root / "build" / f"{rel}.o"
        if base.stat().st_mtime_ns > linked or (root / rel).stat().st_mtime_ns > base.stat().st_mtime_ns:
            raise ValueError(f"{rel} changed after the ROM was linked: run setup again.")
    listed = []
    for rel in found:
        name = rel[:-2]
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / "build" / f"{rel}.o", target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"build/{rel}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    if not listed:
        raise ValueError("There are no C files to measure.")
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"the built ROM is identical to yours: {len(listed)} source files to measure")
    return True
