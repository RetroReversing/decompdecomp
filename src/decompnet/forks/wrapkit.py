"""N64 decompilations built through a compiler wrapper in `decomp/` (fzurita's Battle for Naboo, Indiana Jones and
Rogue Squadron): `decomp/Makefile` compiles each C file with `tools/sn64_cc_wrap.py`, which finds its compilers in one
toolchain folder, and links a ROM identical to the retail one.

The app gives that folder its own pinned compilers (symlinks), and a `GNUmakefile` beside the project's Makefile
points the build at them; the repository's files are left as they are. There is no objdiff.json and there are no
target objects, so both come from the build: only when the linked ROM has the MD5 the README names (the user's own
game) are its objects, which then are the game's bytes, kept as the targets.

Rogue Squadron's repository matches Rev A only. With the 1.0 cartridge nothing is linked: `rs_unit.py` looks for each
compiled function in that ROM and writes the targets."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

from . import rs_unit

DECOMP = "decomp"
WRAPPER = f"{DECOMP}/tools/sn64_cc_wrap.py"
MAKEFILE = f"{DECOMP}/GNUmakefile"
ROM = "baserom.z64"
TOOLCHAIN = ".decomp-wtf/toolchain"
_MARK = "# Written by decompdecomp"
# Rogue Squadron: the MD5 its README names (Rev A), and the first release's.
_RS_REV_A, _RS_V10 = "2e458d7cc355d7918493b0e0362c9a20", "47cac4e2a6309458342f21a9018ffbf0"
_UNIT = re.compile(r"^\$\(BUILD\)/(\S+)\.o: (\S+\.c)(?: [^\n]*)?\n(?:\t.*\n)*?\t\$\(CC_WRAP\)", re.M)
_OUT = re.compile(r"^ROM_OUT\s*:?=\s*\$\(BUILD\)/([\w.-]+\.z64)\s*$", re.M)
# the wrapper's compiler folders, and the app's pack that fills each
_PACKS = {"gcc2951_w32": "gcc-2.95.1-n64", "ido53": "ido-5.3", "kmc": "gcc-2.7.2-kmc", "gcc2.8.1pm": "gcc-2.8.1-pm"}
_BINUTILS = ("as", "ld", "objcopy", "objdump", "nm", "ar", "ranlib", "readelf", "strip")


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def detect(root: Path) -> bool:
    return (root / WRAPPER).is_file() and "CC_WRAP" in _text(root / DECOMP / "Makefile") and digest(root) is not None


def digest(root: Path) -> str | None:
    """The retail ROM's MD5, as the README names it."""
    found = re.search(r"MD5[^0-9a-fA-F\n]{0,8}([0-9a-fA-F]{32})\b", _text(root / "README.md"))
    return found[1].lower() if found else None


def digests(root: Path) -> set[str]:
    """The ROMs the project can be set up with."""
    named = digest(root)
    return {named, _RS_V10} if named == _RS_REV_A else {named}


def first_release(root: Path) -> bool:
    """Whether the ROM in place is Rogue Squadron 1.0, which the repository's own build can't reproduce."""
    rom = root / ROM
    return digest(root) == _RS_REV_A and rom.is_file() and hashlib.md5(rom.read_bytes()).hexdigest() == _RS_V10


def units(root: Path) -> list[tuple[str, str]]:
    """(object path under build/ without .o, source path under decomp/) for every C file the Makefile compiles."""
    return [(obj, source) for obj, source in _UNIT.findall(_text(root / DECOMP / "Makefile"))
            if ".." not in obj.split("/") and ".." not in source.split("/") and (root / DECOMP / source).is_file()]


def toolchain(root: Path, log=print, install=None, folder=None) -> Path:
    """The folder of compilers the wrapper reads, as links to the app's installs."""
    from .. import toolchains

    install = install or (lambda tid: toolchains.install(tid, log=log))
    folder = folder or (lambda tid: toolchains.root() / tid)
    base = root / TOOLCHAIN
    shutil.rmtree(base, ignore_errors=True)  # (links only: nothing of the installs goes with them)

    def link(at: Path, to: Path):
        if not to.exists():
            raise FileNotFoundError(f"{to.name} is missing from {to.parent.name}: reinstall it in Compilers & tools")
        at.parent.mkdir(parents=True, exist_ok=True)
        at.symlink_to(to)

    text = _text(root / WRAPPER) + _text(root / DECOMP / "Makefile")
    for name, pack in _PACKS.items():
        profile = {"gcc2951_w32": "gcc2951_w32_", "ido53": "ido53_", "kmc": "kmc_", "gcc2.8.1pm": "gcc281_"}[name]
        if f"--profile={profile}" not in text:
            continue
        install(pack)
        if name == "ido53":
            for file in folder(pack).iterdir():
                link(base / name / file.name, file)
        else:
            link(base / name / "cc1", folder(pack) / "cc1")
    install("binutils-mips")
    for tool in _BINUTILS:
        link(base / "binutils" / "usr" / "bin" / f"mips-linux-gnu-{tool}",
             folder("binutils-mips") / f"mips-ps2-decompals-{tool}")
    if sys.platform == "darwin":  # the wrapper runs `cpp`; Apple's is clang's traditional one, which keeps no macros
        shim = base / "bin" / "cpp"
        shim.parent.mkdir(parents=True)
        shim.write_text('#!/bin/sh\nexec /usr/bin/clang -E -x c "$@"\n', encoding="utf-8")
        shim.chmod(0o755)
    return base


def makefile(root: Path) -> str:
    base = (root / TOOLCHAIN).resolve()
    return "\n".join([
        f"{_MARK} (forks/wrapkit.py): the app's compilers and your ROM for the project's own Makefile.",
        f"export BFN_TOOLCHAIN_DIR := {base}",
        f"export IJIM_TOOLCHAIN_DIR := {base}",
        f"export RS_TOOLCHAIN_DIR := {base}",
        f"export PATH := {base}/bin:$(PATH)",
        "export PYTHONDONTWRITEBYTECODE := 1",
        f"override PYTHON := {shlex.quote(sys.executable)}",
        f"override ROM := {(root / ROM).resolve()}",
        "include Makefile",
        *(rs_unit.overrides() if first_release(root) else []), ""])


def prepare(root: Path, log=print, **tools) -> bool:
    if not detect(root):
        return False
    if " " in str(root.resolve()):
        raise ValueError("This project's build can't run from a folder with a space in its path.")
    target = root / MAKEFILE
    if target.exists() and not _text(target).startswith(_MARK):
        raise ValueError(f"The repository has its own {MAKEFILE}; follow its README.")
    toolchain(root, log=log, **tools)
    target.write_text(makefile(root), encoding="utf-8")
    _exclude(root)
    return True


def _exclude(root: Path) -> None:
    """Keep the app's files and everything made from the game out of the repository's commits."""
    exclude = root / ".git" / "info" / "exclude"
    if not exclude.parent.is_dir():
        return
    current = _text(exclude)
    wanted = [f"/{MAKEFILE}", "/objdiff.json", f"/{ROM}", "/.decomp-wtf/",
              f"/{DECOMP}/build/", f"/{DECOMP}/expected/", f"/{DECOMP}/extracted/"]
    missing = [line for line in wanted if line not in current.split()]
    if missing:
        exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                           + "\n".join(missing) + "\n", encoding="utf-8")


def commands(root: Path, jobs: int) -> list[list[str]]:
    if first_release(root):
        objects = [f"build/{obj}.o" for obj, _source in units(root)]
        return [["make", "-C", DECOMP, f"-j{jobs}", *objects], [sys.executable, "-B", str(Path(rs_unit.__file__))]]
    return [["make", "-C", DECOMP, "extract"], ["make", "-C", DECOMP, f"-j{jobs}", "all"]]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json and the targets, from a build that reproduced the retail ROM (1.0: from rs_unit.py's plan)."""
    if first_release(root):
        return _planned(root, log)
    out = _OUT.search(_text(root / DECOMP / "Makefile"))
    built = root / DECOMP / "build" / out[1] if out else None
    if built is None or not built.is_file() or hashlib.md5(built.read_bytes()).hexdigest() != digest(root):
        raise ValueError("The build did not reproduce your ROM, so it can't be used to measure matches.")
    found = [(obj, source, root / DECOMP / "build" / f"{obj}.o") for obj, source in units(root)]
    for obj, source, base in found:
        if not base.is_file():
            raise ValueError(f"The build made no object for {source}.")
        if base.stat().st_mtime_ns > built.stat().st_mtime_ns:  # rebuilt alone since the link: not what was checked
            raise ValueError(f"{source} was rebuilt after the ROM was linked: run setup again.")
    listed = []
    for obj, source, base in found:
        target = root / DECOMP / "expected" / f"{obj}.o"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base, target)
        listed.append({"name": obj, "target_path": f"{DECOMP}/expected/{obj}.o",
                       "base_path": f"{DECOMP}/build/{obj}.o",
                       "metadata": {"source_path": f"{DECOMP}/{source}", "complete": True}})
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "custom_args": ["-C", DECOMP], "build_target": False, "units": listed},
        indent=1), encoding="utf-8")
    log(f"the built ROM is identical to yours: {len(listed)} source files to measure")
    return True


def _planned(root: Path, log) -> bool:
    try:
        planned = json.loads((root / rs_unit.PLAN).read_text(encoding="utf-8"))["units"]
    except (OSError, ValueError, KeyError) as error:
        raise ValueError(f"The functions were not listed: run setup again ({error}).") from error
    listed = [{"name": u["name"], "target_path": f"{DECOMP}/expected/{u['name']}.o",
               "base_path": f"{DECOMP}/build/{u['name']}.o",
               "metadata": {"source_path": u["source"], "complete": u["complete"]}} for u in planned]
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "custom_args": ["-C", DECOMP], "build_target": False, "units": listed},
        indent=1), encoding="utf-8")
    log(f"{len(listed)} source files to measure against your ROM")
    return True
