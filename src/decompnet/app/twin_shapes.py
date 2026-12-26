"""Matched neighbours that are a function's look-alike once turned round, for the look-alike fit (app/twin_fit_autopilot.py).

twin_drafts finds donors by their instructions. Two kinds of twin have other instructions all the way through and sit beside the
function in the game:

- its mirror: one saves a record's members into globals, the other restores them. Every load is the other's store, and every
  assignment has its sides swapped;
- its other width: `modf` beside `modff`. Every `.s` is a `.d`, and the constants are the other precision's.

Each is a source the fit starts from; the judge decides.
"""
import json
import logging
import re
import struct
from collections import Counter
from difflib import SequenceMatcher

from ..arch import mips_values
from ..arch.mips_flow import Flow
from . import regional_adapt, twin_evidence
from .twins import apply

NEAR = 16       # functions on each side of it that are looked at
SHARED = .6     # of the globals one writes, those the other reads
ALIKE = .7      # of the instructions, once in the same width
LVALUE = r'(?:\*\s*)?(?:\(\s*[\w *]+\)\s*)?&?[A-Za-z_]\w*(?:\s*(?:->|\.)\s*\w+|\s*\[[^\[\]=]*\])*'


def _words(fn, big):
    refs = {int(r[0]) // 4: (int(r[1]), int(r[2]), 0) for r in json.loads(fn['relocs'] or '[]') if len(r) >= 3}
    return twin_evidence.words(fn['target'] or b'', big), refs


def _globals(accesses):
    return Counter((base[1] + base[2] + offset) for kind, base, offset, *_ in accesses.values()
                   if base[0] == 'address' and isinstance(base[1], int))


def is_mirror(one, other):
    """Whether each function (words, refs, address) writes the globals the other reads."""
    one, other = Flow(*one), Flow(*other)
    ways = [(_globals(one.stores), _globals(other.loads)), (_globals(one.loads), _globals(other.stores))]
    shared, whole = sum((a & b).total() for a, b in ways), sum(max(a.total(), b.total()) for a, b in ways)
    return shared >= 4 and shared >= whole * SHARED


def mirrored(source, function):
    """The C with the two sides of every assignment between two places swapped, or None when there are fewer than three."""
    from ..forks import csource
    span = csource.find(source, function)
    if span is None:
        return None
    code = regional_adapt._code_only(source)
    found = [m for m in re.finditer(rf'(?<=[;{{}}\n])(\s*)({LVALUE})\s*=\s*({LVALUE})\s*;', code) if span[0] <= m.start() < span[1]]
    if len(found) < 3:
        return None
    return twin_evidence.replace(source, [(m.start(), m.end(), f'{m[1]}{source[slice(*m.span(3))]} = {source[slice(*m.span(2))]};') for m in found])


def _wide(word):
    """The instruction in double precision."""
    op = word >> 26
    if op in (49, 57):
        return word + (4 << 26)
    return word | 1 << 21 if op == 17 and word >> 21 & 31 == 16 else word


def _kinds(words):
    out = []
    for word in words:
        op = word >> 26
        if word == 0 or op == 17 and word >> 21 & 31 in (0, 1, 4, 5):
            continue  # (a double is moved in two halves, with other nops)
        out.append((op, word & 63) if op == 0 else (17, word >> 21 & 31, word & 63) if op == 17 else op)
    return out


def is_other_width(donor, target):
    """'wide' when the target is the donor in double precision, 'narrow' when it is in single, else None."""
    def doubles(words):
        # (but not the float registers a function keeps for its caller, saved as pairs)
        return sum(w >> 26 in (53, 61) and w >> 21 & 31 != 29 or w >> 26 == 17 and w >> 21 & 31 == 17 for w in words)
    if bool(doubles(donor)) == bool(doubles(target)):
        return None
    way = 'wide' if doubles(target) else 'narrow'
    raised = [_kinds([_wide(w) for w in words]) for words in (donor, target)]
    if len(raised[0]) < 12 or SequenceMatcher(None, *raised, autojunk=False).ratio() < ALIKE:
        return None
    return way


def _constants(words, refs, read, double):
    """The numbers the function loads into float registers from its constants, in order, each once."""
    out, high = [], {}
    for i, word in enumerate(words):
        op, rs, rt, low = word >> 26, word >> 21 & 31, word >> 16 & 31, word & 0xffff
        if op == 15:
            high[rt] = low << 16
        elif op == 17 and rs == 4 and rt in high and not double:
            out.append(struct.unpack('>f', high[rt].to_bytes(4, 'big'))[0])
        elif op == (53 if double else 49) and i in refs and refs[i][0] == mips_values.LO16:
            size = 8 if double else 4
            data = bytes(read(refs[i][1] + refs[i][2], size) or b'')
            if len(data) == size:
                out.append(struct.unpack('>d' if double else '>f', data)[0])
    return list(dict.fromkeys(x for x in out if x == x and x))


def resized(source, function, way, constants):
    """The C in the other precision; `constants`: the target's numbers, for the C's distinct ones in the order it writes them."""
    from ..forks import csource
    span = csource.find(source, function)
    if span is None:
        return None
    code, edits, seen = regional_adapt._code_only(source), [], []
    narrow, wide = {'float': 'double', 'f32': 'f64'}, {'double': 'float', 'f64': 'f32'}
    for m in re.finditer(r'\b(?:float|f32|double|f64)\b', code):
        new = (narrow if way == 'wide' else wide).get(m[0])
        if new and (span[0] <= m.start() < span[1] or re.search(rf'\b{re.escape(function)}\s*\(', code[m.start():code.find(';', m.start()) + 1])):
            edits.append((m.start(), m.end(), new))
    numbers = [m for m in re.finditer(r'(?<![\w.])(\d+\.\d*(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+)([fF]?)(?![\w.])', code) if span[0] <= m.start() < span[1]]
    for m in numbers:
        if float(m[1]) and float(m[1]) not in seen:
            seen.append(float(m[1]))
    values = dict(zip(seen, constants)) if len(seen) == len(constants) else {}
    for m in numbers:
        value = values.get(float(m[1]), float(m[1]))
        text = m[1] if value == float(m[1]) else repr(value) if way == 'wide' else format(value, '.9g')
        if not re.search(r'[.e]', text):
            text += '.0'
        edits.append((m.start(), m.end(), text + ('' if way == 'wide' else 'f')))
    return twin_evidence.replace(source, edits)


def _turned_to(net, proj, fn, donor, target, big, header):
    """The donor's C turned into the function's shape, with the types it needs, or None when it is no such twin."""
    from .twin_drafts import needed_types
    name, theirs = fn['name'], _words(donor, big)
    source = apply(donor['matched_source'], {donor['name']: name})
    if is_mirror((*theirs, donor['vram']), (*target, fn['vram'])):
        made = mirrored(source, name)
    elif way := is_other_width(theirs[0], target[0]):
        made = resized(source, name, way, _constants(*target, net.reader(proj, fn), way == 'wide'))
    else:
        made = None
    if not made:
        return None
    return needed_types(donor['matched_source'], net._context(proj['id'], donor['unit'])['header'], header,
                        {donor['name']: name}, net.symbols(proj['id'])) + made


def donors(net, proj, fn, header):
    """[(donor row, 1.0, [its C turned into this function's shape], '')]: as twin_drafts.look_alikes, from the functions around it."""
    if proj['arch'] != 'mips' or not fn['target'] or net.fork_slug(proj['slug']):
        return []
    store, big, out = net.project_store(proj['id']), bool(proj['big_endian']), []
    target = _words(fn, big)
    # By address, not by unit: a function split off into a file of its own still lies beside its neighbour.
    around = [row for side, order in (('<', 'DESC'), ('>', 'ASC')) for row in store.all(
        f'SELECT * FROM functions WHERE project_id=? AND vram{side}? ORDER BY vram {order} LIMIT {NEAR}', proj['id'], fn['vram'])]
    for donor in around:
        if donor['status'] != 'matched' or not donor['matched_source'] or not donor['target']:
            continue
        sizes = sorted((len(donor['target']), len(fn['target'])))
        if sizes[0] < sizes[1] * .5:
            continue
        try:
            made = _turned_to(net, proj, fn, donor, target, big, header)
        except (ValueError, IndexError, KeyError):  # C or code its readers can't take apart costs only this neighbour
            logging.getLogger('decompdecomp').warning('twin shapes: %s from %s', fn['name'], donor['name'], exc_info=True)
            continue
        if made:
            out.append((donor, 1.0, [made], ''))
    return out[:2]
