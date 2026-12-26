"""Matched look-alikes in the user's other games, for the look-alike fit (app/twin_fit_autopilot.py).

twin_drafts finds donors in the function's own game. A sequel has the function a nop apart, and a library routine open here for
weeks was matched in five other games with another compiler: the C is the same, so it is judged under this function's settings, those of
the matched functions around it and the donor's own, and fitted under the ones that come closest.

The similar-code pass (similar_matches.py) tries another game's C from 90 % likeness, renamed, and changes a constant at most. Here
the names it can't map, other members and missing statements are the fit's work, as for a donor of the same game.
"""
import json
import logging
import time
from collections import Counter
from itertools import groupby

from .. import similarity, toolchains
from . import donor_library, donor_shape, lookalike_profiles, twin_drafts, twin_evidence

FLOOR = .8       # another game's code is another project's habits: further off it is rarely the same function
MIN_WORDS = 8    # shorter functions look like everything
LOOKED_AT = 48   # hits asked of the index: the same library routine is in many games
EQUALS = 6       # of the equally alike ones, those read
MAX_AGE = 900.0  # seconds before the games are asked again what they matched
OTHER = 1.5      # how much closer the donor's settings have to be than this game's
NEAR = 12        # matched neighbours whose settings are asked
_FILLED: dict = {}  # (home, big endian) -> when


def _library(net, proj):
    """The index of every compatible game's matched functions, at most MAX_AGE old, or None."""
    from .shared_reuse import compatible
    from .twins import DONOR_KINDS
    if not donor_library.available():
        return None  # (in Python the index of a large home takes gigabytes)
    big = bool(proj['big_endian'])
    library, key = donor_library.of(net, big), (str(net.store.path), big)
    for _ in range(2):  # (a function split again empties the index: every game is then read once more)
        if time.monotonic() - _FILLED.get(key, float('-inf')) <= MAX_AGE and library.stamps and library.index.alive():
            break
        rows, stamps = [], {}
        asked = [other['id'] for other in compatible(net, proj) if net.is_rom(other)]
        for pid in asked:
            stamp = tuple(r['revision'] for r in donor_library._rows(
                net, pid, 'SELECT revision FROM read_revisions WHERE kind IN (?,?) ORDER BY kind', *DONOR_KINDS))
            if library.stamps.get(pid) == stamp and library.index is not None and library.index.alive():
                continue
            rows += [(pid, r['function_id'], r['fingerprint']) for r in donor_library._rows(net, pid,
                     "SELECT i.function_id,i.fingerprint FROM cross_game_index i JOIN main.functions f ON f.id=i.function_id "
                     "AND f.status='matched' WHERE i.project_id=?", pid)]
            stamps[pid] = stamp
        if library.fill(net, rows) is None:
            return None
        library.stamps.update(stamps)
        if len(library.stamps) >= len(asked):
            _FILLED[key] = time.monotonic()
    return library


def closest(net, proj, fn, count):
    """[(donor row with its game's row as `project`, similarity)], closest first, one for each different code."""
    if proj['arch'] != 'mips' or not fn['target'] or len(fn['target']) < 4 * MIN_WORDS or net.fork_slug(proj['slug']):
        return []
    library = _library(net, proj)
    if library is None:
        return []
    big, out, seen = bool(proj['big_endian']), [], set()
    hits = [(library.have[fid][0], fid, score) for fid, score in library.index.query_mips_scores(
        bytes(fn['target']), big, LOOKED_AT) if score >= FLOOR and library.have[fid][0] != proj['id']]
    own = _settings(net, proj, fn)
    for score, alike in groupby(sorted(hits, key=lambda hit: -hit[2]), key=lambda hit: hit[2]):
        rows = []
        for pid, fid, _ in list(alike)[:EQUALS]:  # (the same routine in a dozen games: one built as this game is, if any)
            found = donor_library._rows(net, pid, "SELECT * FROM functions WHERE id=? AND project_id=? AND status='matched'", fid, pid)
            if found and found[0]['matched_source'] and found[0]['target']:
                game = net.peek_project(pid, 'SELECT * FROM projects WHERE id=?', pid)
                donor = {**found[0], 'project': game}
                rows.append((_settings(net, game, donor) != own, len(rows), donor))
        for *_, donor in sorted(rows, key=lambda row: row[:2]):
            ops = tuple(similarity.mips_mnemonics(donor['target'], big, donor['vram'] or 0))
            if ops not in seen:
                seen.add(ops)
                out.append((donor, score))
        if len(out) >= count:
            return out[:count]
    return out


def _settings(net, proj, fn):
    from .twin_fit_autopilot import _settings
    return _settings(net, proj, fn)


def look_alike(net, proj, fn, header, donor, score):
    """(donor, similarity, sources, its C under the target's name) as twin_drafts.look_alikes gives, or None."""
    from .similar_matches import relocations
    from .twins import apply, rom_print
    game, big = donor['project'], bool(proj['big_endian'])
    try:
        with net.borrowed_project(game['id']):
            theirs, header_a = net.symbols(game['id']), net._context(game['id'], donor['unit'])['header']
            syms = net.symbols(proj['id'])
            ops_a = similarity.mips_mnemonics(donor['target'], big, donor['vram'] or 0)
            ops_b = similarity.mips_mnemonics(fn['target'], big, fn['vram'] or 0)
            if donor_shape.conflict(proj['arch'], ops_a, relocations(donor), ops_b, relocations(fn)):
                return None
            pa, pb = rom_print(donor, proj['arch'], big, theirs.label), rom_print(fn, proj['arch'], big, syms.label)
            names = {donor['name']: fn['name']}
            sources = twin_drafts.transplant(donor, fn, theirs, pa, pb, ops_a, ops_b, header_a, header, big, True, syms, names)
            types = twin_drafts.needed_types(donor['matched_source'], header_a, header, names, syms)
    except Exception:  # noqa: BLE001 - a donor the alignment can't read costs only its candidate
        logging.getLogger('decompdecomp').debug('twin elsewhere: %s from %s', fn['name'], donor['name'], exc_info=True)
        return None
    raw = twin_drafts.needed_types(donor['matched_source'], header_a, header, {donor['name']: fn['name']}, syms)
    return (donor, score, [types + s for s in sources[:5]],
            raw + apply(donor['matched_source'], {donor['name']: fn['name']})) if sources else None


def neighbours_settings(net, proj, fn):
    """The settings most of the matched functions around `fn` are built with, when they are two or more."""
    store = net.project_store(proj['id'])
    around = [row for side, order in (('<', 'DESC'), ('>', 'ASC')) for row in store.all(
        "SELECT name,vram,size,rom_offset FROM functions WHERE project_id=? AND status='matched' AND "
        f'vram{side}? ORDER BY vram {order} LIMIT {NEAR // 2}', proj['id'], fn['vram'])]
    found = Counter(json.dumps(s) for s in (_settings(net, proj, row) for row in around) if s)
    return next((json.loads(s) for s, n in found.most_common(1) if n > 1), None)


def options(net, proj, fn, donor):
    """[(settings, what its score is multiplied by)] a donor's C is tried under: the function's own (None), its neighbours' and the
    donor's. The donor's have to be clearly closer: KMC GCC put a matrix routine 100 points nearer than the compiler it was then matched with."""
    own, found = _settings(net, proj, fn), [(None, 1)]
    allowed = {c.id for c in net.console(proj).compilers_for(net.cfg(proj))}
    for settings, weight in (neighbours_settings(net, proj, fn), 1), (_settings(net, donor['project'], donor), OTHER):
        if settings and settings != own and settings not in [s for s, _ in found] and settings['toolchain'] in allowed \
                and toolchains.installed(settings['toolchain']):
            found.append((settings, weight))
    return found


def closest_settings(net, proj, fn, sources, options):
    """The one of `options` (None: the function's own) the first source comes closest under."""
    best = None
    for settings, weight in options if sources else ():
        found = lookalike_profiles.measure(net, proj, fn, twin_evidence.undescribed(sources[0], fn['name']), settings)
        if found is None:
            continue
        score = 0 if found.exact else found.score * weight
        if best is None or score < best[0]:
            best = score, settings
        if found.exact:
            break
    return best[1] if best else None
