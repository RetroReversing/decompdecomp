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

Work a home carries on after a restart (its helpers, app/agents.py) is told from a copy's the same way, by a mark that
also holds the folder's path (`mark`): a drive can get another device number when the computer starts again, which
matters to no process (they ended with it) but would make a home's own helpers look copied.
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


def mark(home) -> str | None:
    """What a record of work this home may carry on keeps: its identity and its path. None as for `of`."""
    identity = of(home)
    return f"{identity} {Path(home).resolve()}" if identity else None


def foreign(home, recorded) -> bool:
    """Whether a `mark` was made by another home than this one: the same folder has the same identity (renamed or
    not), or the same path and inode under a new device number. False where either isn't known. A record with only
    an identity (`of`, what helpers kept before marks) has no path to compare: its inode decides."""
    mine = mark(home)
    if not mine or not recorded or recorded == mine:
        return False
    (identity, _, path), (its_identity, _, its_path) = mine.partition(" "), recorded.partition(" ")
    if identity == its_identity:
        return False
    return bool(its_path) and path != its_path or identity.rpartition("-")[2] != its_identity.rpartition("-")[2]
