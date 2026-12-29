"""Cheap checkout-only frontend revision snapshots; no Python module reloading."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

from . import edition

_versions = {}  # the last revision seen -> its version, so an unchanged page doesn't read its files again


def asset_version(root: Path | None = None) -> str:
    """What the page's scripts and styles hold now, for their addresses and the offline copies' name. The app's
    version and commit can stay the same over an update, and a browser then ran an old script beside the new ones
    split out of it: every name in both was declared twice."""
    seen = snapshot(root) if root else snapshot()
    root = root or Path(__file__).with_name('static')
    key = (str(root), repr(seen))
    if key not in _versions:
        digest = hashlib.sha256()
        for path in sorted(p for p in root.rglob('*') if p.suffix in ('.js', '.css', '.html')):
            try:
                digest.update(path.relative_to(root).as_posix().encode() + b'\0' + path.read_bytes())
            except OSError:
                continue  # Editors can atomically replace a file during a scan.
        _versions.clear()
        _versions[key] = digest.hexdigest()[:12]
    return _versions[key]


def versioned(page: str, version: str) -> str:
    """The page with each script's and style's address naming its version, so no older copy can answer for it."""
    return re.sub(r'((?:src|href)="/assets/[^"?#]+\.(?:js|css))"', rf'\1?v={version}"', page)


def enabled():
    return edition.DEV and os.environ.get('DECOMP_LIVE_RELOAD', '1') != '0'


def snapshot(root: Path | None = None):
    root = root or Path(__file__).with_name('static')
    groups = {'css': [], 'page': []}
    for path in sorted(root.rglob('*')):
        try:
            if not path.is_file():
                continue
            stat = path.stat()
        except OSError:
            continue  # Editors can atomically replace a file during a scan.
        groups['css' if path.suffix == '.css' else 'page'].append(
            (path.relative_to(root).as_posix(), stat.st_mtime_ns, stat.st_size))
    return {key: hashlib.sha256(repr(value).encode()).hexdigest() for key, value in groups.items()}
