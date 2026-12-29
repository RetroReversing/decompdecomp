"""jrnelluc/xg2-decomp's layout (Extreme-G 2, N64): SN GCC 2.8.1 compiles one function per file, with the unfinished
ones as drafts in port/drafts.

The repository's own matching build needs a disassembly it never published, so `xg2_unit.py` does that part: it takes
the code blocks out of the user's ROM, compiles every file with the repository's own `tools/cc.py` steps (run with the
app's compiler), and makes each target from the ROM's own bytes. Setup stops unless every file in src/ compiles to
exactly those bytes."""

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
PLAN = ".decomp-wtf/xg2.json"
UNIT = Path(__file__).with_name("xg2_unit.py")
# The No-Intro USA dump. (The repository's splat config names another digest; its code blocks are this ROM's.)
SHA1 = "ed0a50086ef9a89f5b445c20ab6f365165959630"


def detect(root: Path) -> bool:
    return ("gcc2.8.1sn" in _text(root / "tools/cc.py") and (root / "tools/extract_code.py").is_file()
            and (root / "xg2_main.yaml").is_file() and (root / "port/drafts").is_dir())


def needs(root: Path) -> dict:
    return {"what": "your Extreme-G 2 (USA) N64 ROM", "path": ROM, "sha1": SHA1, "auto": True,
            "help": "Supply an original cartridge ROM in .z64, .v64 or .n64 byte order."}


def command(*args: str) -> str:
    return " ".join([shlex.quote(sys.executable), "-B", shlex.quote(str(UNIT)), *args])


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
    for tid in ("sn-n64-281", "wibo", "psyq-obj-parser", "binutils-mips"):
        install(tid)
    links = root / LINKS
    shutil.rmtree(links, ignore_errors=True)  # (links only)
    links.mkdir(parents=True)
    for name, tid in (("sn", "sn-n64-281"), ("wibo", "wibo"), ("psyq", "psyq-obj-parser"),
                      ("binutils", "binutils-mips")):
        (links / name).symlink_to(folder(tid))
    target.write_text(f"{_MARK} (forks/xg2kit.py): setup adds a rule for each function.\n", encoding="utf-8")
    exclude = root / ".git" / "info" / "exclude"
    if exclude.parent.is_dir():
        current = _text(exclude)
        missing = [line for line in (f"/{MAKEFILE}", "/objdiff.json", f"/{ROM}", "/build/", "/extracted/",
                                     "/.decomp-wtf/") if line not in current.split()]
        if missing:
            exclude.write_text(current + ("" if current.endswith("\n") or not current else "\n")
                               + "\n".join(missing) + "\n", encoding="utf-8")
    return True


def commands(root: Path, jobs: int) -> list[list[str]]:
    return [[sys.executable, "-B", str(UNIT), "plan", str(jobs)], ["make", f"-j{jobs}", "all"]]


def write_objdiff(root: Path, log=print) -> bool:
    """objdiff.json from the plan, which was written only after src/ compiled to the ROM's bytes."""
    try:
        units = json.loads((root / PLAN).read_text(encoding="utf-8"))["units"]
    except (OSError, ValueError, KeyError) as error:
        raise ValueError(f"The functions were not listed: run setup again ({error}).") from error
    listed = [{"name": u["name"], "target_path": f".decomp-wtf/expected/{u['name']}.o",
               "base_path": f"build/xg2/{u['name']}.o",
               "metadata": {"source_path": u["source"], "complete": u["source"].startswith("src/")}}
              for u in units]
    (root / "objdiff.json").write_text(json.dumps(
        {"custom_make": "make", "build_target": False, "units": listed}, indent=1), encoding="utf-8")
    log(f"{len(listed)} functions to measure")
    return True
