"""Banshee64/offroad-decomp's Off Road Challenge (N64) decompilation: one C file for each of the game's objects,
compiled with KMC GCC 2.7.2 (IDO 5.3 where a file says so), each marked with the addresses it replaces.

The repository builds by splitting the ROM with tools it doesn't ship, and compiles with the KMC and SDK files of a
Windows kit under wine. A `GNUmakefile` compiles each file with the app's own KMC GCC, IDO and libultra headers
instead, and `offroad_check.py` compares every object with its bytes of the ROM. Only when all of them are identical
are those objects, which then are the game's code, kept as the targets."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
from pathlib import Path

MANIFEST = "configs/offroad.c_replacements.tsv"
HELPER = "scripts/kmc_text_blob.py"
CHECKSUM = "offroad.us.sha1"
ROM = "baseroms/offroad.us.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
BUILD = "build/dd"
EXPECTED = ".decomp-wtf/expected"
LEDGER = f"{BUILD}/verified.json"
CHECK = Path(__file__).with_name("offroad_check.py")
PACKS = {"kmc": "gcc-2.7.2-kmc", "ido": "ido-5.3", "binutils": "binutils-mips", "ultralib": "ultralib-source"}
_SOURCE_DIRS = ("src/game", "src/audio", "src/libultra", "src/libgcc", "src/frontend")
_MODULE = re.compile(r"/\*\s*module:\s*0x[0-9A-Fa-f]{8}\s+0x[0-9A-Fa-f]{8}\s*\*/")
_MARK = "# Written by decompdecomp"
# The repository's own markers and the flags it accepts in them (scripts/kmc_text_blob.py).
_KMC = re.compile(r"/\*\s*kmc-flags:([^*]*)\*/")
_IDO = re.compile(r"/\*\s*ido:\s*(5\.3)([^*]*)\*/")
_IDO_ALLOWED = {"-O1", "-O2", "-O3", "-g", "-g3", "-mips1", "-mips2", "-Wab,-r4300_mul"}
_INCLUDES = f"-Iinclude -I{LINKS}/ultralib/include -I{LINKS}/ultralib/include/PR"


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def sha1(root: Path) -> str | None:
    found = re.match(r"([0-9a-f]{40})\b", _text(root / CHECKSUM))
    return found[1] if found else None


def detect(root: Path) -> bool:
    return (root / MANIFEST).is_file() and (root / HELPER).is_file() and sha1(root) is not None


def needs(root: Path) -> dict:
    return {"what": "your Off Road Challenge (USA) N64 ROM", "path": ROM, "sha1": sha1(root), "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order."}


def sources(root: Path) -> list[str]:
    """Every C file of the build: the modules, then the single functions no module covers."""
    found = [p for folder in _SOURCE_DIRS for p in sorted((root / folder).rglob("*.c"))
             if _MODULE.search(_text(p)[:2000])]
    found += sorted((root / "src/c_targets").glob("*.c"))
    rels = [p.relative_to(root).as_posix() for p in found]
    return [rel for rel in rels if re.fullmatch(r"[\w./-]+", rel)]


def _compile(source: str) -> str:
    ido = _IDO.search(source)
    if ido:
        flags = [f for f in ido[2].split() if f in _IDO_ALLOWED]
        if not any(f.startswith(("-O", "-g")) for f in flags):
            flags.append("-O2")
        if not any(f.startswith("-mips") for f in flags):
            flags.append("-mips1")
        return f"$(IDO_CC) -c -G 0 -non_shared -Xfullwarn -Xcpluscomm {' '.join(flags)} {_INCLUDES}"
    own = _KMC.search(source)
    debug = " -g" if own and "-g" in own[1].split() else ""
    # (ultralib's ultratypes.h makes s32 a long, against the project's own int: the SDK the project uses doesn't
    # pull it in through gbi.h, so it is kept out.)
    return f"$(KMC_CC) -B$(dir $(KMC_CC)) -c -O2 -mips3 -mgp32 -mfp32 -G 0{debug} -D_ULTRATYPES_H_ {_INCLUDES}"


def makefile(root: Path) -> str:
    lines = [f"{_MARK} (forks/offroadkit.py): one object for each source, checked against the ROM.",
             f"KMC_CC := {LINKS}/kmc/gcc", f"IDO_CC := {LINKS}/ido/cc", "", ".PHONY: verify objects",
             "verify: objects",
             f"\t{shlex.quote(sys.executable)} {shlex.quote(str(CHECK))} . {LINKS}/binutils", ""]
    objects = []
    for rel in sources(root):
        target = f"{BUILD}/{rel[:-2]}.o"
        objects.append(target)
        lines += [f"{target}: {rel}", "\t@mkdir -p $(dir $@)", f"\t{_compile(_text(root / rel))} -o $@ $<", ""]
    lines += ["objects: " + " ".join(objects), ""]
    return "\n".join(lines)


def prepare(root: Path, log=print, install=None, folder=None) -> bool:
    if not detect(root):
        return False
    from .. import toolchains

    target = root / MAKEFILE
    if target.exists() and not _text(target).startswith(_MARK):
        raise ValueError(f"The repository has its own {MAKEFILE}; follow its README.")
    links = root / LINKS
    links.mkdir(parents=True, exist_ok=True)
    for name, tid in PACKS.items():
        (install or (lambda t: toolchains.install(t, log=log)))(tid)
        link = links / name
        link.unlink(missing_ok=True)
        link.symlink_to((folder or (lambda t: toolchains.root() / t))(tid))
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
    return [["make", f"-j{jobs}", "verify"]]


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
    newer = [p for folder in ("src", "include") for p in (root / folder).rglob("*")
             if p.suffix in (".c", ".h", ".s") and p.stat().st_mtime_ns > checked]
    if newer:
        raise ValueError(f"{newer[0].name} changed after the check: run setup again.")
    listed = []
    for rel in verified["matched"]:
        if not re.fullmatch(r"src/[\w./-]+\.c", rel) or ".." in rel.split("/"):
            continue
        name = rel[4:-2]
        target = root / EXPECTED / f"{name}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / BUILD / f"{rel[:-2]}.o", target)
        listed.append({"name": name, "target_path": f"{EXPECTED}/{name}.o", "base_path": f"{BUILD}/{rel[:-2]}.o",
                       "metadata": {"source_path": rel, "complete": True}})
    if not listed:
        raise ValueError("The check found no matching files.")
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"every C file matches your ROM: {len(listed)} source files to measure")
    return True
