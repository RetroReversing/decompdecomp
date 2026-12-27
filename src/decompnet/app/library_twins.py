"""The user's "library code" decisions, carried to identical functions in their other games.

A person who set a function aside as library code said what the code is, and the same code in another game is the same
library. Without this each game asked again: m4a's MPlayMain, set aside in Catz, stayed open in Dogz for agents and
deep searches. Detection's own verdicts need no carrying, as each game's detection finds them itself.

Only the user's word on library code is carried: not "no C makes it", which can be about one game's split, and not a
decision that was itself carried. A function the user gave back to the agents stays with them, and so does every
function of a project whose library setting is off.
"""
import json
import time

from ..network import NetworkError
from ..read_cache import ReadPending, patiently
from . import sdk_assembly
from .twins import ACROSS_MIN_BYTES, SQL_CHUNK, log, rom_print

# What Network.set_aside_by_you writes for library code. A carried decision is worded otherwise, so it isn't a donor.
DECIDED = ("project_id=? AND status='asm' AND json_extract(meta,'$.not_c.you') IS NOT NULL "
           "AND json_extract(meta,'$.asm_code') LIKE 'you set it aside as library code%'")


def decisions(twins, proj, other) -> dict[str, tuple[str, str]]:
    """Fingerprint -> (function, the user's reason) for what the user set aside as library code in `other`."""
    net = twins.net
    if bool(net.fork_slug(other['slug'])) != bool(net.fork_slug(proj['slug'])):
        return {}  # a ROM's fingerprints and an imported project's list their relocations differently
    # A peek: most games have no such decision, and stay closed
    if not net.peek_project(other['id'], f"SELECT 1 AS found FROM functions WHERE {DECIDED} LIMIT 1", other['id']):
        return {}
    rows = net.peek_project_rows(other['id'], f"SELECT id,name,target,relocs,meta FROM functions WHERE {DECIDED} ORDER BY id",
                                 other['id'])
    if net.fork_slug(proj['slug']):
        prints = twins._fork_prints(other, function_ids=[row['id'] for row in rows])
    else:  # (Twins.prints leaves set-aside functions out)
        big = bool(net.cfg(other).get('big_endian', True))
        prints = {row['id']: rom_print(row, other['arch'] or 'mips', big, str) for row in rows}
    out = {}
    for row in rows:
        found = prints.get(row['id'])
        if found is not None and found.size >= ACROSS_MIN_BYTES:
            why = json.loads(row['meta'])['not_c']['you'].get('why') or 'library code'
            out.setdefault(found.key, (row['name'], why))
    return out


def carry(twins, proj, others, job=None) -> int:
    """Set aside the open functions of `proj` identical to one the user set aside as library code in another game.
    Returns how many. Too short a function is left alone (ACROSS_MIN_BYTES), as is one identical to a function
    matched here: that code is this game's to match."""
    net = twins.net
    if proj['slug'] in net.links or not sdk_assembly.enabled(net, proj):
        return 0
    known = {}
    for other in others:
        if job is not None and job.stop.is_set():
            return 0
        try:
            for key, (name, why) in decisions(twins, proj, other).items():
                known.setdefault(key, (other, name, why))
        except (ReadPending, NetworkError, OSError, ValueError, KeyError) as error:
            log.info('library decisions: %s left for the next pass: %s', other['slug'], error)
    if not known:
        return 0
    store = net.project_store(proj['id'])
    alike = {fid: p.key for fid, p in patiently(lambda: twins.prints(proj), what='the twin fingerprints').items()
             if p.key in known}
    ids, rows = sorted(alike), []
    for at in range(0, len(ids), SQL_CHUNK):
        rows += store.all("SELECT id,name,status,meta FROM functions WHERE id IN (SELECT value FROM json_each(?))",
                          json.dumps(ids[at:at + SQL_CHUNK]))
    matched = {alike[row['id']] for row in rows if row['status'] == 'matched'}
    count = 0
    for row in rows:
        meta = json.loads(row['meta'] or '{}')
        key = alike[row['id']]
        if row['status'] != 'open' or meta.get('reopened') or key in matched:
            continue
        other, name, why = known[key]
        # The user's own word, so what respects that word (boundary repairs, reconsidering agents' verdicts) does here too
        meta['not_c'] = {**meta.get('not_c', {}), 'you': {'model': 'you', 'why': why, 't': time.time()}}
        meta['asm_code'] = f"library code, identical to {name} in {other['name']}, which you set aside: {why}"
        with store.tx() as db:
            if db.execute('SELECT 1 FROM claims WHERE function_id=?', (row['id'],)).fetchone():
                continue  # someone is on it: the next pass looks again
            if not db.execute("UPDATE functions SET status='asm', meta=? WHERE id=? AND status='open' AND meta IS ?",
                              (json.dumps(meta), row['id'], row['meta'])).rowcount:
                continue
            net._event(db, proj['id'], None, 'not_c', f"{row['name']}: set aside as library code, identical to {name} in "
                                                     f"{other['name']}, which you set aside")
        count += 1
    if count and job is not None:
        job.asm = getattr(job, 'asm', 0) + count
    return count
