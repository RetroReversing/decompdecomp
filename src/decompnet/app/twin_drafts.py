"""A machine draft taken from a close matched look-alike in the same game, judged beside m2c's.

When a function's instructions are nearly those of a function the game already matched (the similarity search
`find_similar` uses), that function's matched C with this function's names is often a closer start than m2c's draft.
The transplant is the one the similar-code reuse pass makes (`similar_matches`): the names come from the
relocations both functions fill at the same aligned instructions (`twins.rom_renames`), and it is refused when one
name would have to mean two things; constants the aligned immediates change are substituted where that is
unambiguous (`similar_matches.literal_variants`). Here it is only a draft candidate: the raw draft is judged first
and stays the stored seed, and a best is only replaced by a better one.

What renaming leaves different, and look-alikes further off, are fitted by the saved-source pass (twin_fit_autopilot.py).

ROM mode, MIPS (where the similarity search reads instructions); project mode has twins by object fingerprints but
not this alignment yet (ROADMAP).
"""
import re

# Project setting (`twin_drafts`, default on): measured in docs/learnings/finding/draft-start-candidates.md.
SETTING = 'twin_drafts'
FLOOR = .9        # instruction similarity at least this (similar_matches.MIN_SIMILARITY)
DONORS = 2        # matched look-alikes tried, closest first
RATIO = .75       # sizes at most this far apart


def enabled(cfg) -> bool:
    return bool((cfg or {}).get(SETTING, True))


def transplant(donor, target, syms, pa, pb, ops_a, ops_b, header_a, header_b, big, partial=False,
               syms_b=None, renamed=None):
    """[source] for `target` from `donor`'s matched C (rows with name, target, relocs, matched_source), or [] when
    the names can't be mapped consistently. `pa`/`pb`: their prints (twins.rom_print), `ops_*` their mnemonics.
    `syms_b`: the target's names when it is in another game; `renamed`: a dictionary given what was renamed."""
    from . import twin_addresses, twin_fields
    from .similar_matches import _aligned_prints, literal_variants, relocations
    from .twins import _declared, apply, rom_renames

    source = donor['matched_source'] or ''
    if not source:
        return []
    if [(o, t) for o, t, _ in relocations(donor)] == [(o, t) for o, t, _ in relocations(target)]:
        left, right = pa, pb
    else:
        left, right = _aligned_prints(donor, target, pa, pb, ops_a, ops_b)
    used_a, used_b = left.addrs, right.addrs
    names = rom_renames(syms, source, left, right, donor['name'], target['name'], syms_b)
    if names is None:
        if not partial:
            return []
        names = {}  # one name is two things here: the fit renames each use by its own instruction (twin_evidence.symbols)
    if syms_b is None:
        names = {old: new for old, new in names.items() if not _stays(old, syms, used_a, used_b)}
    names = {**names, donor['name']: target['name']}
    words = set(re.findall(r'\b[A-Za-z_]\w*\b', source))
    names = {old: new for old, new in names.items() if old in words}
    if renamed is not None:
        renamed.update(names)
    prelude = _declared(header_a, header_b, names, donor['name'])
    moved = apply(twin_addresses.between(source, left, right), names)
    # another field of the same table, or a literal where the donor loads a global (app/twin_fields.py)
    out = [prelude + v for v in twin_fields.variants(source, names, list(zip(used_a, used_b)), donor, target, syms,
                                                     apply, big)] if syms_b is None else []
    out.append(prelude + moved)
    out += [prelude + v for v in exchanged(source, names, donor['name'])] if partial else []
    out += [prelude + v for v in literal_variants(moved, donor, target, big)]
    if partial and (bare := _undeclared(moved, header_b)) != moved:
        out.append(prelude + bare)
    return list(dict.fromkeys(out))


def _stays(name, syms, used_a, used_b):
    """Whether more of a global's uses are the same address in the target than another one. Where the two functions differ a pair of uses can be
    two things that only stand in the same place, and rom_renames skips equal pairs: one such pair renamed a display list's cursor in all of
    its fifty commands."""
    own = {address for address, symbol in syms.by_addr.items() if symbol.name == name}
    same = [a == b for a, b in zip(used_a, used_b) if a in own]
    return sum(same) * 2 > len(same)


def _undeclared(source, header):
    """The source without its own one-line declarations of what this function's header declares, and with one of each name it declares twice:
    another unit's prototype of a shared callee can differ, and so do those of two callees that both have one name now. Nothing of the
    look-alike builds with either."""
    line = re.compile(r'^(?:extern\s+)?[A-Za-z_][\w\s*]*?\b([A-Za-z_]\w*)\s*(?:\([^(){};]*\)|(?:\[[^\]\n]*\])*)\s*;[ \t]*$', re.M)
    known = {m[1] for m in line.finditer(header)}

    def kept(m):
        if m[0].startswith(('typedef', 'return')):
            return m[0]
        if m[1] in known:
            return ''
        known.add(m[1])
        return m[0]
    return line.sub(kept, source)


def exchanged(source, names, function):
    """[C with two globals exchanged only where the function uses them itself] when `names` exchanges some: the file's helpers keep
    theirs, then also what the function passes those. A setter both share stores the same two globals in the same order."""
    from ..forks import csource
    from .twin_evidence import _arguments
    from .twins import apply
    turned = {old: new for old, new in names.items() if new in names or old in names.values()}
    span = csource.find(source, function)
    helpers = set(re.findall(r'\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*\{', source[:span[0]])) - {'if', 'for', 'while', 'switch'} if span and turned else ()
    if not helpers:
        return []
    rest, (lo, hi) = {old: new for old, new in names.items() if old not in turned}, span
    kept = [(arguments[0][0], arguments[-1][1]) for m in re.finditer(rf'\b(?:{"|".join(map(re.escape, helpers))})\s*\(', source[lo:hi])
            if (arguments := _arguments(source, lo + m.end() - 1))]
    out = []
    for keep in ([], kept) if kept else ([],):
        text, at = apply(source[:lo], rest), lo
        for first, last in keep:
            if first >= at:
                text, at = text + apply(source[at:first], names) + apply(source[first:last], rest), last
        out.append(text + apply(source[at:hi], names) + apply(source[hi:], rest))
    return out


def needed_types(source, header_a, header_b, names, syms):
    """What `source` is written with that only the donor's header declares, with what those declarations need (a donor in
    another file of the game: without its record types its C doesn't build here)."""
    from ..seeds import declarations
    from .similar_matches import donor_types
    if header_a == header_b:
        return ''
    items, wanted, kept = declarations(donor_types(header_a, header_b, names, syms)), set(re.findall(r'[A-Za-z_]\w*', source)), set()
    for _ in range(8):
        more = {k for k, d in enumerate(items) if k not in kept and wanted & set(d.names)}
        if not more:
            break
        kept |= more
        for k in more:
            wanted |= set(re.findall(r'[A-Za-z_]\w*', items[k].text))
    return ''.join(items[k].text.strip() + '\n' for k in sorted(kept))


def look_alikes(net, proj, fn, header, floor=FLOOR, ratio=RATIO, count=DONORS, partial=False):
    """[(donor row, similarity, sources, its C under the target's name)] from `fn`'s closest matched look-alikes in its own
    game, closest first. `partial`: a donor whose names conflict is kept, for a fit that sorts them out."""
    if proj['arch'] != 'mips' or not fn['target'] or net.fork_slug(proj['slug']):
        return []
    from .. import similarity
    from . import donor_shape
    from .similar_matches import relocations
    from .twins import apply, rom_print

    out = []
    syms = net.symbols(proj['id'])
    store = net.project_store(proj['id'])
    big = bool(proj['big_endian'])
    for row, score in net.similar(proj, fn, top=count * 2):
        if len(out) >= count or row['status'] != 'matched' or score < floor:
            continue
        donor = store.one("SELECT * FROM functions WHERE project_id=? AND name=? AND status='matched'", proj['id'], row['name'])
        if donor is None or not donor['matched_source'] or not donor['target']:
            continue
        sizes = sorted((len(donor['target']), len(fn['target'])))
        if sizes[0] < sizes[1] * ratio:
            continue
        try:
            pa, pb = rom_print(donor, proj['arch'], big, syms.label), rom_print(fn, proj['arch'], big, syms.label)
            ops_a = similarity.mips_mnemonics(donor['target'], big, donor['vram'] or 0)
            ops_b = similarity.mips_mnemonics(fn['target'], big, fn['vram'] or 0)
            if donor_shape.conflict(proj['arch'], ops_a, relocations(donor), ops_b, relocations(fn)):
                continue  # a different shape of memory access: its C was never this function's
            header_a = net._context(proj['id'], donor['unit'])['header']
            sources = transplant(donor, fn, syms, pa, pb, ops_a, ops_b, header_a, header, big, partial)
            types = needed_types(donor['matched_source'], header_a, header, {donor['name']: fn['name']}, syms)
        except Exception:  # noqa: BLE001 - a donor the alignment can't read costs only its candidate
            continue
        if sources:
            out.append((donor, score, [types + s for s in sources[:5]], types + apply(donor['matched_source'], {donor['name']: fn['name']})))
    return out


def candidates(net, proj, fn, header):
    """[(family, source)] from the closest matched look-alikes of `fn` in its own game."""
    return [('twin_draft', f'/* draft from the matched look-alike {donor["name"]} ({score:.0%} similar), tried by autopilot */\n' + source)
            for donor, score, sources, _ in look_alikes(net, proj, fn, header) for source in sources]
