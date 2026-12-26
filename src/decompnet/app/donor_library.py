"""One index of what every matched function in the user's games looks like, kept by the process that searches it.

The similar-code pass (similar_matches.py) built it again each pass from code kept in a cache of 100,000 functions. A home
with 227,000 matches then indexed only the last 100,000 it had read, so a sequel's 98 % twin was never found, and nothing
was ever in the cache at the next pass. The code is now read from each game as it is indexed and not kept; the
index itself (about 120 MB in the Rust worker for those 227,000, 9 s to fill) is kept, and a later pass adds only what matched since.
A function that is no longer matched stays in it: whoever asks looks the donor up in its own game before using it.
"""
import json
import threading

from .. import rust_similarity, similarity

BATCH = 2000
_LIBRARIES: dict = {}  # (home, big endian) -> Library
_LOCK = threading.Lock()


class Library:
    def __init__(self, big):
        self.big, self.index, self.have, self.lock = big, None, {}, threading.Lock()
        self.stamps = {}  # project id -> what its matches were stamped when it was last read (twin_elsewhere.py)

    def fill(self, net, rows):
        """The index with every one of `rows` [(project id, function id, fingerprint)] in it, or None without the Rust worker."""
        with self.lock:
            rows = [(pid, fid, hash(print_)) for pid, fid, print_ in rows]
            if self.index is None or not self.index.alive() or any(self.have.get(fid, (pid, h))[1] != h for pid, fid, h in rows):
                self.index, self.have, self.stamps = similarity.ShingleIndex(), {}, {}  # (or a function was split again: its code is another)
                if not self.index.alive():
                    self.index = None
                    return None
            missing = {}
            for pid, fid, h in rows:
                if fid not in self.have:
                    missing.setdefault(pid, {})[fid] = h
            for pid, ids in missing.items():
                wanted = list(ids)
                for start in range(0, len(wanted), BATCH):
                    found = [(r['id'], r['target']) for r in _rows(net, pid,
                             'SELECT id,target FROM main.functions WHERE id IN (SELECT value FROM json_each(?))',
                             json.dumps(wanted[start:start + BATCH])) if r['target']]
                    self.index.add_mips_batch(found, self.big)
                    self.have.update((fid, (pid, ids[fid])) for fid, _ in found)
            return self.index


def _rows(net, pid, sql, *args):
    peek = getattr(net, 'peek_project_rows', None)  # (without opening every game of the home)
    return peek(pid, sql, *args) if peek is not None else net.project_store(pid).all(sql, *args)


def of(net, big) -> Library:
    with _LOCK:
        return _LIBRARIES.setdefault((str(net.store.path), bool(big)), Library(bool(big)))


def available() -> bool:
    return rust_similarity.available()
