"""Where a look-alike and the function differ in what one element is, for the look-alike fit (app/twin_adapt.py).

The function works on element `n` of an array of records where its look-alike has the record's members as globals of their own
(one player's state, then every player's), or its array's elements are longer. Both change every access through them at once,
so no single row says it: the scale of the index does.
"""
import re
from collections import Counter

from ..forks import csource
from . import regional_adapt, twin_evidence

DECLARED = r'^[ \t]*(?:extern\s+)?([A-Za-z_][\w \t]*?[\s*]+)\b{}\s*(\[\s*\w*\s*\])?\s*;[ \t]*$'


def scaled(base):
    """(index, bytes of an element, what the array starts at) of `array + index * bytes`, or None."""
    if base[0] != 'op' or base[1] != '+':
        return None
    for one, other in (base[2:4], base[3:1:-1]):
        if one[0] == 'op' and one[1] == '*' and one[3][0] == 'int' and 1 < one[3][1] < 0x8000:
            return one[2], one[3][1], other
    return None


def _parameter(value):
    """(its number, whether it is a short) of a parameter as it is, or as a short."""
    if value[0] == 'param':
        return value[1], False
    return (value[2][1], True) if value[:2] == ('cast', 'short') and value[2][0] == 'param' else None


def _read(flow):
    """[(address, access, what indexes it or None)] of the globals a body reads and writes, in order, each once."""
    out = []
    for _, (access, base, offset, *_) in sorted([*flow.loads.items(), *flow.stores.items()]):
        found = scaled(base)
        array = found[2] if found else base
        if array[0] == 'address':
            out.append((array[1], array[2] + offset, access, found and (*found[:2],)))
    return list(dict.fromkeys(out))


def _uses(source, name):
    """Spans of the global in the C's functions: `name[0]` when it is an array, `name` when not; None when used another way."""
    code = regional_adapt._code_only(source)
    declared = re.search(DECLARED.format(re.escape(name)), code, re.M)
    if not declared:
        return None
    out = []
    for m in re.finditer(rf'(?<![\w.])(?<!->)(&\s*)?{re.escape(name)}\b(\s*\[\s*0\s*\])?', code):
        if declared.start() <= m.start() < declared.end():
            continue
        if m[1] or bool(m[2]) != bool(declared[2]):
            return None
        out.append((m.start(), m.end()))
    return declared, out


def records(body, target, flow, resolve, name_at, named, function):
    """[the C with globals of the look-alike as members of element `n` of an array, `n` a parameter it may have to get].
    `named`: its parameters' names in order; `resolve`: a name's address."""
    straight = {(a, access[0]) for a, _, access, index in _read(flow) if index is None}
    groups = {}
    for address, at, access, index in _read(flow):
        found = index and _parameter(index[0])
        if found and isinstance(address, int):
            groups.setdefault((*found, index[1]), []).append((address + at, access))
    ours = {}
    for symbol, at, access, index in _read(body.flow):
        if index is None and at == 0 and isinstance(symbol, str) and (resolve(symbol), access[0]) not in straight:
            ours.setdefault(symbol, access)
    span, out = csource.find(body.source, function), []
    if span is None:
        return []
    for (n, short, size), places in groups.items():
        base = min(a for a, _ in places)
        members = {}
        for address, access in places:
            members.setdefault(address - base, access)
        if n > len(named) or max(members) >= size:
            continue
        rest, chosen = dict(ours), {}
        for at, access in members.items():
            symbol = next((s for s, a in rest.items() if a == access), None)
            if symbol is None:
                break
            chosen[at] = symbol
            del rest[symbol]
        if len(chosen) != len(members):
            continue
        found = {at: _uses(body.source, symbol) for at, symbol in chosen.items()}
        if any(uses is None or not uses[1] for uses in found.values()):
            continue
        index = named[n] if n < len(named) else next(x for x in (f'arg{n}', 'element', 'which') if not re.search(rf'\b{x}\b', body.source))
        name, end, fields, edits = name_at(base), 0, [], []
        for at in sorted(chosen):
            declared, uses = found[at]
            if at > end:
                fields.append(f'char pad{end:X}[{at - end:#x}];')
            fields.append(f'{declared[1].strip()} m{at:X};')
            end = at + members[at][0]
            edits.append((*declared.span(), ''))
            edits += [(lo, hi, f'{name}[{index}].m{at:X}') for lo, hi in uses]
        if end < size:
            fields.append(f'char pad{end:X}[{size - end:#x}];')
        edits.append((span[0], span[0], f'extern struct {{ {" ".join(fields)} }} {name}[];\n'))
        if n == len(named):
            opening = re.compile(rf'\b{re.escape(function)}\s*\(').search(body.source, *span).end() - 1
            close = body.source.find(')', opening)
            kind = 'short' if short else 'int'
            edits.append((opening + 1, close, f'{body.source[opening + 1:close].strip()}, {kind} {index}' if named else f'{kind} {index}'))
        out.append(twin_evidence.replace(body.source, edits))
    return out


def strides(body, flow, sizes):
    """[the C with a struct as long as the target's elements are], from the scales of the indexes in the paired instructions."""
    votes = {}
    for i, j in body.pairs.items():
        one, other = (f.loads.get(k) or f.stores.get(k) for f, k in ((body.flow, i), (flow, j)))
        mine, theirs = (x and scaled(x[1]) for x in (one, other))
        if mine and theirs and mine[1] != theirs[1]:
            votes.setdefault(mine[1], {}).setdefault(theirs[1], []).append(i)
    items = regional_adapt.structs(body.source) if votes else []
    laid = sizes(body.source, items) if items else None
    out = []
    for was, counts in votes.items():
        now = max(counts, key=lambda n: len(counts[n]))
        for item, (fields, size) in zip(items, laid or ()):
            if size != was:
                continue
            at = item.match.start(3) + len(item.body.rstrip())
            if now > was:
                out.append(twin_evidence.replace(body.source, [(at, at, f' char tail{was:X}[{now - was:#x}];')]))
                continue
            offset, length = fields[-1]
            last = re.search(r'\[\s*\w+\s*\]\s*;\s*$', item.body)
            if last and re.match(r'\s*(?:unsigned\s+)?(?:char|u8|s8)\b', item.members[-1][0]) and offset < now and offset + length > now:
                lo = item.match.start(3) + last.start()
                out.append(twin_evidence.replace(body.source, [(lo, at, f'[{now - offset:#x}];')]))
    return out


def _entries(flow):
    """({parameter: offsets its floats are read at}, the parameters' words read as floats) of a body."""
    through, plain = {}, set()

    def seen(value, real=False):
        if isinstance(value, tuple) and value:
            if value[0] == 'fparam' or real and value[0] == 'param':
                plain.add(value)
            elif value[0] in ('op', 'cast') and value[1] not in ('int', 'short', 'char', 'unsigned int'):
                for part in value[2:]:
                    seen(part, real)
    for (_, _, real), base, offset in flow.loads.values():
        if base[0] == 'param' and real:
            through.setdefault(base[1], set()).add(offset)
        elif base[0] == 'frame' and offset + base[1] >= 0 and real:
            plain.add(('param', (offset + base[1]) // 4))
    for (_, real), base, _, value in flow.stores.values():
        if base[0] != 'frame':
            seen(value, real)
    for register, value in flow.defined.values():
        seen(value, register >= 32)
    return through, plain


def vectors(body, flow, signature, sizes):
    """[the C with its pointer to three floats as three float parameters, or its three float parameters as a pointer to them],
    when the target takes them the other way."""
    from .twin_statements import places
    if not signature:
        return []
    named, (lo, hi) = signature[2], signature[3]
    texts = [t.strip() for t in body.source[lo:hi].split(',')] if named else []
    if len(texts) != len(named):
        return []
    (mine, _), (theirs, plain) = _entries(body.flow), _entries(flow)
    where = {entry: k for k, (entry, _) in enumerate(places(named).items())}
    fresh = [n for n in ('toX', 'toY', 'toZ', 'from') if not re.search(rf'\b{n}\b', body.source)]
    if len(fresh) < 4:
        return []
    code, out = regional_adapt._code_only(body.source), []
    for n, offsets in mine.items():  # a pointer here, three floats there
        k = where.get(('param', n))
        if k is None or not offsets <= {0, 4, 8} or len(offsets) < 2 or n in theirs or not any(('param', n + i) in plain for i in (0, 1, 2)):
            continue
        name = named[k][0]
        alias = re.search(rf'^[ \t]*(?:[\w \t]+\*\s*)?(\w+)\s*=\s*(?:\([^()]*\)\s*)?{re.escape(name)}\s*;', code[hi:], re.M)
        members = _member_offsets(body.source, sizes)
        edits, good = [(lo, hi, ', '.join([*texts[:k], *(f'float {x}' for x in fresh[:3]), *texts[k + 1:]]))], True
        if alias:
            edits.append((hi + alias.start(), hi + alias.end(), ''))
        for m in re.finditer(rf'\b(?:{re.escape(name)}{"|" + re.escape(alias[1]) if alias else ""})\b(\s*->\s*(\w+)|\s*\[\s*(\d)\s*\])?', code[hi:]):
            if alias and alias.start() <= m.start() < alias.end():
                continue
            at = members.get(m[2]) if m[2] else 4 * int(m[3]) if m[3] else None
            good = good and at in (0, 4, 8)
            if good:
                edits.append((hi + m.start(), hi + m.end(), fresh[at // 4]))
        if good and len(edits) > 1:
            out.append(twin_evidence.replace(body.source, edits))
    for n, offsets in theirs.items():  # three floats here, a pointer there
        run = [where.get(('param', n + i)) for i in (0, 1, 2)]
        if n in mine or None in run or not offsets <= {0, 4, 8} or len(offsets) < 2 or run != list(range(run[0], run[0] + 3)) \
                or not all(re.search(r'\b(?:float|f32)\b', texts[k]) for k in run):
            continue
        first, edits = run[0], []
        for i, k in enumerate(run):
            edits += [(hi + m.start(), hi + m.end(), f'{fresh[3]}[{i}]') for m in re.finditer(rf'(?<![\w.>]){re.escape(named[k][0])}\b', code[hi:])]
        edits.append((lo, hi, ', '.join([*texts[:first], f'float *{fresh[3]}', *texts[first + 3:]])))
        out.append(twin_evidence.replace(body.source, edits))
    return out


def _member_offsets(source, sizes):
    """{member: its offset} of the C's structs, with x, y and z of a type that isn't in it."""
    out = {'x': 0, 'y': 4, 'z': 8}
    items = regional_adapt.structs(source)
    laid = sizes(source, items) if items else None
    small = [(item, fields) for item, (fields, size) in zip(items, laid or ()) if size <= 16]
    for item, fields in small:
        out.update({name: offset for (_, name), (offset, _) in zip(item.members, fields)})
    return out


def exchanged(body, flow, sizes):
    """[the C with two members of one type in each other's place], when that is how far some of the target's accesses moved."""
    moved = set()
    for i, j in body.pairs.items():
        one, other = (f.loads.get(k) or f.stores.get(k) for f, k in ((body.flow, i), (flow, j)))
        if one and other and one[0] == other[0] and one[1][0] != 'frame' and other[1][0] != 'frame':
            moved.add(other[2] - one[2])
    items = regional_adapt.structs(body.source) if moved - {0} else []
    laid = sizes(body.source, items) if items else None
    out = []
    for item, (fields, _) in zip(items, laid or ()):
        for a, (declared, name) in enumerate(item.members):
            for b in range(a + 1, len(item.members)):
                kind = re.sub(rf'\b{re.escape(name)}\b', '', declared)
                other, second = item.members[b]
                apart = fields[b][0] - fields[a][0]
                if fields[a][1] < 12 or kind != re.sub(rf'\b{re.escape(second)}\b', '', other) or not {apart, -apart} <= moved:
                    continue
                at = item.match.start(3)
                spans = [re.search(rf'\b{re.escape(x)}\b', item.body) for x in (name, second)]
                out.append(twin_evidence.replace(body.source, [(at + s.start(), at + s.end(), x) for s, x in zip(spans, (second, name))]))
    return out[:4]


# ------------------------------------------------------------------ elements stored one after the other through a stepped pointer

STEPS = 4  # stores each followed by the pointer's step before the target is taken to walk it


def stepped(source, function, words):
    """[the C with a run `p[0] = a; p[1] = b; ...` as `*p++ = a; *p++ = b; ...`] where the target steps a pointer between its stores.

    GCC keeps the step after every store; the elements by number, which m2c writes (`((s32 *) p)[1] = 0;` too), are stored through one base."""
    steps = Counter()
    for i, word in enumerate(words):
        if word >> 26 == 9 and word >> 21 & 31 == word >> 16 & 31 != 29 and word & 0xffff in (1, 2, 4, 8):
            near = words[max(0, i - 3):i] + words[i + 1:i + 4]
            steps[word >> 16 & 31] += any(w >> 26 in (40, 41, 43, 57, 61, 63) and w >> 21 & 31 == word >> 16 & 31 and not w & 0xffff for w in near)
    span, code = csource.find(source, function), regional_adapt._code_only(source)
    if not span or max(steps.values(), default=0) < STEPS:
        return []
    out, run = [], []
    for m in [*re.finditer(r'(?<=[;{}])\s*(?:\(\s*\([^()]*\*\s*\)\s*(?=\w+\s*\)))?([A-Za-z_]\w*)\s*\)?\s*\[\s*(\d+)\s*\]\s*=(?!=)([^;]*);', code[span[0]:span[1]]), None]:
        follows = m and run and m.start() == run[-1].end() and m[1] == run[-1][1] and int(m[2]) == len(run)
        if not follows:
            if len(run) >= STEPS:
                name = rf'(?<![\w.>]){run[0][1]}\b'
                if not any(re.search(name, r[3]) for r in run) and not re.search(name, code[span[0] + run[-1].end():span[1]]):
                    text = source
                    for r in reversed(run):
                        text = text[:span[0] + r.start() + len(r[0]) - len(r[0].lstrip())] + f'*{r[1]}++ =' + text[span[0] + r.start(3):]
                    out.append(text)
            run = []
        if m and (follows or int(m[2]) == 0):
            run.append(m)
    return out
