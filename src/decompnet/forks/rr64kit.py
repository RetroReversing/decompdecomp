"""MistakenMuffins/RR64_Decomp's layout (Road Rash 64, N64): a splat project whose C is built by egcs 1.1.0 and SN's
asn64, by a Makefile written for WSL. `rr64_unit.py` does that build with the app's compilers instead."""

from __future__ import annotations

import json
import shlex
import shutil
import sys
from pathlib import Path

from .herculeskit import _MARK, _text

ROM = "baserom.us.z64"
MAKEFILE = "GNUmakefile"
LINKS = ".decomp-wtf/toolchain"
PLAN = ".decomp-wtf/rr64.json"
UNIT = Path(__file__).with_name("rr64_unit.py")
SHA1 = "87727a298f583ec8325f5655088ff21e37b335b2"
TOOLS = (("egcs", "egcs-1.1.0-mips"), ("sn", "sn-n64-272-0006"), ("wibo", "wibo"), ("binutils", "binutils-mips"))


def detect(root: Path) -> bool:
    return ((root / "roadrash64.yaml").is_file() and (root / "tools/egcs_cc.sh").is_file()
            and (root / "tools/lnk2elf.py").is_file())


def needs(root: Path) -> dict:
    return {"what": "your Road Rash 64 (USA) N64 ROM", "path": ROM, "sha1": SHA1, "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order. Building the compiler needs "
                    "a Mac with Xcode's command line tools."}


def command(*args: str) -> str:
    return " ".join([shlex.quote(sys.executable), "-B", shlex.quote(str(UNIT)), *args])


def makefile() -> str:
    """The rules make runs for one edited file (the whole game is built by `plan`)."""
    return "\n".join([
        f"{_MARK} (forks/rr64kit.py).", ".DELETE_ON_ERROR:",
        "SOURCES := $(shell find src -name '*.c')", "HEADERS := $(shell find include src -name '*.h')",
        "all: $(SOURCES:%.c=build/%.o)",
        "build/%.o: %.c $(HEADERS) tools/sn_fixup.py tools/lnk2elf.py", f"\t@{command('cc', '$<', '$@')}", ""])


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
    links = root / LINKS
    shutil.rmtree(links, ignore_errors=True)  # (links only)
    links.mkdir(parents=True)
    for name, tid in TOOLS:
        install(tid)
        (links / name).symlink_to(folder(tid))
    target.write_text(makefile(), encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", f"/{ROM}", "/build/", "/asm/", "/assets/",
                                     "/.decomp-wtf/") if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    return [[sys.executable, "-B", str(UNIT), "plan", str(jobs)], ["make", f"-j{jobs}", "all"]]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json from the plan, which lists only files whose object came from a build that was the ROM."""
    try:
        units = json.loads((root / PLAN).read_text(encoding="utf-8"))["units"]
    except (OSError, ValueError, KeyError) as error:
        raise ValueError(f"The files were not listed: run setup again ({error}).") from error
    listed = [{"name": u["name"], "target_path": f".decomp-wtf/expected/{u['name']}.o",
               "base_path": f"build/{u['name']}.o",
               "metadata": {"source_path": u["source"], "complete": True}} for u in units]
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"{len(listed)} source files to measure")
    return True
