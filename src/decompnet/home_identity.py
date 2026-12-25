"""Which data home a recorded process belongs to, so that a home only ends processes it started itself.

A home records the processes it starts (helpers in its database, compilers in `compiler-processes/`) so that the next
start can end what a crash left. A copy of the home holds the same records: starting an experiment on a copied
database ended the agents of the user's running app, whose pids and start times all matched.

What tells a copy from its original is the folder itself: its device and inode. Everything stored inside the folder,
an id of its own too, is copied with it. A path doesn't do either: it changes when the user moves or renames their
home, and a copy can be put where the original was. The folder's inode stays the same through a rename or a move on
the same drive, and any copy (cp, Finder, a clone, a restored backup) is a new folder with its own.

A home moved to another drive is a new folder as well, indistinguishable from a copy, so it leaves what it started
before the move alone: a leftover that runs on costs less than ending another app's work.
"""
from __future__ import annotations

from pathlib import Path


def of(home) -> str | None:
    """This home folder's identity, without spaces (it goes into process environments). None where the folder is
    missing or its file system numbers no files: then nothing recorded counts as this home's."""
    try:
        info = Path(home).stat()
    except OSError:
        return None
    return f"{info.st_dev}-{info.st_ino}" if info.st_ino else None


def owns(home, recorded) -> bool:
    """Whether a record's owner is this home. A record without one (from before owners were kept) is nobody's: it
    may have come with a copy."""
    return bool(recorded) and recorded == of(home)
