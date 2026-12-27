"""Shortlist donor metadata once; read large function bodies only when a search needs them.

The old per-target query repeatedly loaded hundreds of the same sources and target byte arrays even when
all their trials were cached misses. This cache lasts one reuse pass, so the next pass sees donor changes.
"""
from bisect import bisect_left, bisect_right
from collections import OrderedDict
from contextlib import nullcontext

from ..metadata_rows import rows as metadata_rows

MAX_BODIES = 1024
NEARBY_SLOTS = 32
CONTENT_SLOTS = 48  # donors found by what their code looks like, ahead of the size-ordered rest
# Donor shapes outlive a pass: a matched function's code never changes while its fingerprint stays the same.
_SHAPES: OrderedDict = OrderedDict()
_SHAPES_LIMIT = 100_000
# What ranking a donor needs (its code, relocations, place and size, and whether it has matched C), read from the
# physical row. `SELECT *` went through the detail view, which decompresses every packed text column (assembly, seed,
# best, matched and unpolished C) in a Python callback inside SQLite: the live app's top CPU use, 365 s of 397 s in
# an hour on the matched-source reuse thread, for up to 400 candidates per target of which 3 are tried. Those three
# are read whole again before use (similar_matches: `fresh`), so a polished donor's current C is still what's tried.
LIGHT_COLUMNS = ('id,project_id,name,size,n_insns,target,relocs,status,unit,vram,rom_offset,meta,fingerprint,'
                 'matched_agent_id,matched_at,readable')
# A donor whose matched C is missing from storage still fails here, as reading it whole did (payload_read raises),
# without decompressing the ones that are there.
HAS_MATCHED = ("CASE WHEN typeof(matched_source)='blob' THEN CASE WHEN EXISTS(SELECT 1 FROM text_payloads "
               "WHERE hash=lower(hex(matched_source))) THEN 1 ELSE payload_read(lower(hex(matched_source)),NULL) END "
               "ELSE matched_source IS NOT NULL AND matched_source != '' END AS has_matched")
PLAIN_HAS_MATCHED = "matched_source IS NOT NULL AND matched_source != '' AS has_matched"  # (no packed text yet)


class Donors:
    def __init__(self, net, proj, *, include_self=False):
        self.net = net
        self.project_id = proj['id']
        self.rows = []
        borrowed = getattr(net, 'borrowed_project', lambda pid: nullcontext())
        for project in net.store.all('SELECT id FROM projects' + ('' if include_self else ' WHERE id!=?'),
                                     *(() if include_self else (proj['id'],))):
            with borrowed(project['id']):  # every game is listed here: one that was closed is closed again
                self.rows.extend(self._listed(project['id'], proj))
        self.rows.sort(key=lambda row:(row['size'], row['function_id']))
        self.sizes = [row['size'] for row in self.rows]
        self.bodies = OrderedDict()
        self.queries = {}  # project id -> its light row query (whether its database has packed text)
        self.big = bool(proj['big_endian'])
        self._index = None
        self.by_id = {row['function_id']: row for row in self.rows}

    def _listed(self, pid, proj):
        """The matched donors of project `pid`, when it is for the same processor as `proj`."""
        store = self.net.project_store(pid)
        other = store.one('SELECT id,arch,big_endian FROM projects WHERE id=?', pid)
        if other is None:raise ValueError('Donor project metadata is missing from its database.')
        if (other['arch'], other['big_endian']) != (proj['arch'], proj['big_endian']):return []
        return metadata_rows(store,
            ('function_id','project_id','size','compiler','fingerprint','vram'),
            'SELECT i.function_id,i.project_id,i.size,i.compiler,i.fingerprint,f.vram FROM cross_game_index i '
            "JOIN functions f ON f.id=i.function_id AND f.status='matched' WHERE i.project_id=?", pid)

    def row(self, fid):
        """One donor as `candidates` gives it (None when it is no longer a matched donor of this pass)."""
        meta = self.by_id.get(fid)
        if meta is None:
            return None
        body = self._light(meta['project_id'], fid)
        return {**dict(body), 'compiler': meta['compiler'], 'fingerprint': meta['fingerprint']} if body else None

    def index(self):
        """The shingle index of every donor's code: the process's own (donor_library.py), or without the Rust worker
        one built for this pass from shapes cached across passes."""
        import json

        from .. import similarity
        from . import donor_library
        if self._index is not None:
            return self._index
        if donor_library.available():
            self._index = donor_library.of(self.net, self.big).fill(
                self.net, [(row['project_id'], row['function_id'], row['fingerprint']) for row in self.rows])
            if self._index is not None:
                return self._index
        index = similarity.ShingleIndex()
        by_id = {row['function_id']: row for row in self.rows}
        missing = {}
        for row in self.rows:
            key = (row['project_id'], row['function_id'], row['fingerprint'])
            if key not in _SHAPES:
                missing.setdefault(row['project_id'], []).append(row['function_id'])
        for project_id, ids in missing.items():
            for start in range(0, len(ids), 2000):
                chunk = ids[start:start + 2000]
                for r in self.net.project_store(project_id).all(
                        'SELECT id,target FROM main.functions WHERE id IN (SELECT value FROM json_each(?))',
                        json.dumps(chunk)):
                    row = by_id.get(r['id'])
                    if row is not None and r['target']:
                        shape_key = (project_id, r['id'], row['fingerprint'])
                        _SHAPES[shape_key] = shape = similarity.mips_shape(r['target'], self.big)
                        index.add(r['id'], shape)  # (now: with more donors than the cache holds, it may be gone below)
                        while len(_SHAPES) > _SHAPES_LIMIT:
                            _SHAPES.popitem(last=False)
        for row in self.rows:
            shape = _SHAPES.get((row['project_id'], row['function_id'], row['fingerprint']))
            if shape:
                index.add(row['function_id'], shape)  # (one already in is left)
        self._index = index
        return index

    def closest(self, code: bytes) -> float:
        """How alike the most similar donor is to `code` (0..1): what orders a pass best-first."""
        return self.index().best_mips(code, self.big)

    def _light(self, project_id, fid):
        store = self.net.project_store(project_id)
        if project_id not in self.queries:
            packed = store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='text_payloads'")
            self.queries[project_id] = (f"SELECT {LIGHT_COLUMNS},{HAS_MATCHED if packed else PLAIN_HAS_MATCHED} "
                                        "FROM main.functions WHERE id=? AND status='matched'")
        return store.one(self.queries[project_id], fid)

    def candidates(self, size, low, high, fingerprint, compiler, limit, *, near=None, eligible=None, code=None):
        """Preserve the previous size/distance/id ordering and limit, without reloading cached source blobs.
        With `code` (the open function's target), the donors whose code looks most like it come first."""
        rows = self.rows[bisect_left(self.sizes, low):bisect_right(self.sizes, high)]
        # Filter before the size-ordered cap, while these are still metadata rows.
        rows = [row for row in rows if (row['fingerprint'] != fingerprint or row['compiler'] != compiler)
                and (eligible is None or eligible(row))]
        rows.sort(key=lambda row: (abs(row['size']-size), row['function_id']))
        content_count = 0
        if code and limit > 0:
            allowed = {row['function_id']: row for row in rows}
            found = self.index().query_mips(code, self.big, min(CONTENT_SLOTS, limit),
                                            ratio=0.0, eligible_keys=allowed)
            chosen = set(found)
            rows = [allowed[fid] for fid in found] + [row for row in rows if row['function_id'] not in chosen]
            content_count = len(found)
        if near is not None and limit > 0:
            # Reserve a small local slice before the global cap; keep the rest for other projects.
            nearby = sorted((r for r in rows if r['project_id'] == self.project_id and r['vram'] is not None),
                            key=lambda r: (abs(r['vram'] - near), abs(r['size'] - size), r['function_id']))[:min(NEARBY_SLOTS, limit)]
            selected = {r['function_id'] for r in nearby}
            content = [r for r in rows[:content_count] if r['function_id'] not in selected]
            selected |= {r['function_id'] for r in content}
            rows = content + nearby + [r for r in rows if r['function_id'] not in selected]
        result = []
        for row in rows[:limit]:
            fid = row['function_id']
            if fid not in self.bodies:
                body = self._light(row['project_id'], fid)
                self.bodies[fid] = dict(body) if body else None
            self.bodies.move_to_end(fid)
            body = self.bodies[fid]
            if body is not None:
                result.append({**body, 'compiler':row['compiler'], 'fingerprint':row['fingerprint']})
            if len(self.bodies) > MAX_BODIES:
                self.bodies.popitem(last=False)
        return result
