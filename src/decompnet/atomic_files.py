"""Replacing a file in one step, on Windows too while something reads it."""
import os
import time
from pathlib import Path

# Windows refuses to replace a file another program or thread has open (WinError 5 or 32), if only for the moment a
# build or an antivirus reads it: tried again after these pauses, in seconds, before it fails.
PAUSES = (0.01, 0.05, 0.1, 0.2, 0.5, 1.0)


def replace(temporary: Path, path: Path) -> None:
    """`temporary` in place of `path`: whoever reads it meanwhile sees the old file or the new one, never half."""
    for pause in PAUSES if os.name == "nt" else ():
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            time.sleep(pause)
    os.replace(temporary, path)
