"""Matched functions whose code an open one contains or nearly repeats, as evidence for the repair library.

A handler's arm is often a whole matched function inlined, and a menu's cursor code its sibling's, but a candidate only
ever saw the C of what it calls. `evidence` finds such look-alikes by the instructions they share (whatever their
sizes: `NetworkEngine.similar` ranks whole functions of about one length) and writes each one's file as comment lines,
`//| look-alike NAME` and then `//| ` before every line. The library's lookalike_arms reads them; being a comment, they
stay invisible to the families that read callees' C. What it makes of them is a candidate like any other, for the judge.

ROM projects only: a project-mode function has no code of its own stored to compare (`target`; ROADMAP.md).
"""
import math
import threading
from collections import Counter, OrderedDict

from .. import arch, similarity
from ..store import rows_of

MAX_DONORS = 3
# (a shorter one is an accessor half the game contains; a longer target costs more than an arm is worth)
MIN_INSNS, MAX_INSNS = 20, 800
CONTAINED = .6  # of the look-alike's instruction runs, by how rare they are, those the open function has too
COVERED = .15  # of the open function's, those the look-alike has
SHORTLIST = 48
MAX_SOURCE, MAX_CHARS = 12000, 24000
MAX_PROJECTS = 4

_indexes: OrderedDict = OrderedDict()
_lock = threading.Lock()


def matched_version(store, project_id):
    """Changes whenever which functions are matched, or their code, does: a match, a reopened or removed function
    (matched_evidence), another target after a split or a join (targets). None from a stand-in store that can't say."""
    read = getattr(store, 'read_version', None)
    return None if read is None else (read('matched_evidence', project_id), read('targets', project_id))


def _index(store, project_id, shape, big_endian, version=None):
    """The project's matched functions by their instruction runs; a new match is added, never the whole game again.
    `version` (matched_version): when it is the one already indexed, the matched functions aren't read at all."""
    key = (id(store), project_id)
    held = _indexes.get(key)
    if held is None:
        held = _indexes[key] = (similarity.ShingleIndex(), set(), [None])
        while len(_indexes) > MAX_PROJECTS:
            _indexes.popitem(last=False)
    _indexes.move_to_end(key)
    index, known, indexed = held
    if version is not None and indexed[0] == version:
        return index
    fresh = [row for row in rows_of(store, ('id', 'size'),
        "SELECT * FROM functions WHERE project_id=? AND status='matched' AND target IS NOT NULL "
        'AND gone_mark IS NULL AND n_insns BETWEEN ? AND ?', project_id, MIN_INSNS, MAX_INSNS) if (row['id'], row['size']) not in known]
    for at in range(0, len(fresh), 500):
        ids = [row['id'] for row in fresh[at:at + 500]]
        rows = store.all(f"SELECT id, size, target FROM functions WHERE id IN ({','.join('?' * len(ids))})", *ids)
        index.add_batch([((row['id'], row['size']), shape(row['target'], big_endian)) for row in rows if row['target']])
        known.update((row['id'], row['size']) for row in rows)
    indexed[0] = version  # (taken before the read: a change made meanwhile is read next time)
    return index


def find(store, proj, fn):
    """[(name, its matched C)] of the look-alikes, the one that explains the most of the function first."""
    fn = dict(fn)
    shape = arch.get(proj['arch']).code_shape
    code = fn.get('target')
    if shape is None or not code or not MIN_INSNS <= (fn.get('n_insns') or 0) <= MAX_INSNS:
        return []
    big_endian = bool(proj['big_endian'])
    mine = shape(code, big_endian)
    version = matched_version(store, proj['id'])
    with _lock:
        near = [key for key in _index(store, proj['id'], shape, big_endian, version).query(mine, SHORTLIST + 1, ratio=0)
                if key[0] != fn['id']]
    if not near:
        return []
    rows = store.all(
        f"SELECT id, name, target, matched_source FROM functions WHERE id IN ({','.join('?' * len(near))}) "
        "AND status='matched' AND target IS NOT NULL AND LENGTH(matched_source) BETWEEN 1 AND ? ORDER BY name",
        *(key[0] for key in near), MAX_SOURCE)
    own = similarity.shingles(mine)
    theirs = {row['name']: similarity.shingles(shape(row['target'], big_endian)) for row in rows}
    seen = Counter(run for runs in [own, *theirs.values()] for run in runs)

    def weight(runs):
        # a run every one of them has (a prologue, a return) says nothing
        return sum(math.log((len(theirs) + 2) / seen[run]) for run in runs)
    ranked = []
    for row in rows:
        shared, whole, all_mine = (weight(runs) for runs in (own & theirs[row['name']], theirs[row['name']], own))
        if whole and all_mine and shared / whole >= CONTAINED and shared / all_mine >= COVERED:
            ranked.append((-shared, row['name'], row['matched_source']))
    return [(name, source) for _, name, source in sorted(ranked)[:MAX_DONORS]]


def evidence(net, proj, fn):
    out, size = [], 0
    for name, source in find(net.project_store(proj['id']), proj, fn):
        text = '\n'.join([f'//| look-alike {name}', *(f'//| {line}'.rstrip() for line in source.splitlines())])
        if size + len(text) <= MAX_CHARS:
            out.append(text)
            size += len(text)
    return '\n'.join(out)
