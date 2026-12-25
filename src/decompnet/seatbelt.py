"""macOS's sandbox around each compile of submitted C (compiler._wrap), where Linux uses bwrap.

The source check (source_rules) refuses an include of an outside file; this is what holds if something gets past it.
A compiler reads the system, its own toolchain and its compile folder; it can't read the user's files (their home,
other drives, temporary folders), write anywhere but that folder, or reach the network.

`DECOMP_COMPILER_SANDBOX=0` turns it off (a compiler that needs something this refuses).
"""

from __future__ import annotations

import functools
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger("decompnet.seatbelt")

PROGRAM = "/usr/bin/sandbox-exec"
# Where the user's own files are. The rest of the file system stays readable: compilers, their libraries and the
# tools they start are spread over it, and a list of allowed places broke with each new one.
PRIVATE = ("/Users", "/Volumes", "/private/tmp", "/private/var/folders")


@functools.lru_cache(maxsize=1)
def available() -> bool:
    if sys.platform != "darwin" or os.environ.get("DECOMP_COMPILER_SANDBOX", "").strip().lower() in (
            "0", "off", "false", "no"):
        return False
    try:  # (it can't be applied inside another sandbox)
        ran = subprocess.run([PROGRAM, "-p", "(version 1)(allow default)", "/usr/bin/true"],
                             capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        ran = None
    if ran is None or ran.returncode:
        log.warning("sandbox-exec can't be used here: compiles run without the macOS sandbox")
        return False
    return True


def _quoted(path: str) -> str:
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'


@functools.lru_cache(maxsize=256)
def _resolved(path: str) -> str:
    return os.path.realpath(path)


def profile(write: str, read: tuple[str, ...]) -> str:
    """`write`: the compile folder. `read`: what else the compile reads, files or folders."""
    home = os.path.expanduser("~")
    private = [*PRIVATE, _resolved(home), *([_resolved(os.environ["DECOMP_HOME"])] if os.environ.get("DECOMP_HOME") else [])]
    deny = " ".join(f"(subpath {_quoted(p)})" for p in dict.fromkeys(private))
    allow = " ".join(f"(subpath {_quoted(_resolved(p))})" for p in dict.fromkeys((write, *read)))
    return ("(version 1)(allow default)(deny network*)(deny file-write*)"
            f"(deny file-read-data {deny})"
            f"(allow file-read-data {allow})"
            f"(allow file-write* (subpath {_quoted(_resolved(write))}) (subpath \"/dev\"))")


def wrap(argv: list[str], work: Path, read: tuple[str, ...]) -> list[str]:
    return [PROGRAM, "-p", profile(str(work), read), *argv]
