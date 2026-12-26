"""A look-alike whose parameters are the target's in another order, with some of them something it read from a global record.

Which parameter of the target each of the look-alike's is, is read from what the paired instructions of the two hold (arch/mips_flow.py): a store,
a test or an argument with parameter 6 in the one and parameter 5 in the other is a vote for that pair. A member of a global's record in the
place of a parameter makes it one: `tint->r` becomes a parameter `r`, of the width the target loads it with from its stack home. The list is
then written in the target's order. Its caller tries the result like any other step and keeps it only when it is closer.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from .twin_evidence import replace
from .twin_statements import NAME, places, shape

TYPES = {(1, False): 'unsigned char', (1, True): 'signed char', (2, False): 'unsigned short', (2, True): 'short'}
SIZES = {'u8': 1, 's8': 1, 'char': 1, 'u16': 2, 's16': 2, 'short': 2, 'u32': 4, 's32': 4, 'int': 4, 'f32': 4, 'float': 4, 'long': 4}
MOST = 16  # parameters


def _fields(value):
    """{multiplier: what is packed there} of a word or-ed together from two or more, whichever way the ors nest, or {}."""
    out, todo = {}, [value]
    while todo:
        one = todo.pop()
        if isinstance(one, tuple) and one and one[0] == 'op' and one[1] == '|':
            todo += one[2:4]
            continue
        by = 1
        if one[0] == 'op' and one[1] == '*' and one[3][0] == 'int':
            one, by = one[2], one[3][1]
        if one[0] == 'op' and one[1] == '&' and one[3] in (('int', 0xff), ('int', 0xffff)):  # (a narrow parameter read as a word)
            one = one[2]
        if by in out:
            return {}
        out[by] = one
    return out if len(out) > 1 else {}


def _beside(ours, theirs, votes, members):
    """Votes from two values that are the same expression."""
    if not isinstance(ours, tuple) or not isinstance(theirs, tuple) or not ours or not theirs:
        return
    if theirs[0] == 'param':
        if ours[0] == 'param':
            votes[ours[1]][theirs[1]] += 1
        elif ours[0] == 'load' and ours[2][0] == 'load' and ours[2][2][0] == 'address':
            members[ours][theirs[1]] += 1
        return
    packed, other = _fields(ours), _fields(theirs)
    if packed and packed.keys() == other.keys():
        for by, value in packed.items():
            _beside(value, other[by], votes, members)
    elif ours[0] == theirs[0] and len(ours) == len(theirs) and (ours[0] != 'op' or ours[1] == theirs[1]):
        for a, b in zip(ours[1:], theirs[1:]):
            _beside(a, b, votes, members)


def _votes(writer):
    votes, members = defaultdict(Counter), defaultdict(Counter)
    stores = dict(writer._stores())
    left = []  # a word packed of the same fields as only one other: the alignment misses it when what it packs is loaded otherwise
    for flow, taken in ((writer.ours, stores), (writer.theirs, set(stores.values()))):
        left.append(defaultdict(list))
        for i, (_, _, offset, value) in flow.stores.items():
            if i not in taken and value and (packed := _fields(value)):
                left[-1][offset, frozenset(packed)].append(i)
    stores.update((mine[0], left[1][key][0]) for key, mine in left[0].items() if len(mine) == len(left[1].get(key, ())) == 1)
    for i, j in stores.items():
        if i in writer.ours.stores and j in writer.theirs.stores:
            _beside(writer.ours.stores[i][3], writer.theirs.stores[j][3], votes, members)
            _beside(writer.ours.stores[i][1], writer.theirs.stores[j][1], votes, members)
    for i, j in writer.body.pairs.items():
        if i in writer.ours.tests and j in writer.theirs.tests:
            ours, theirs = writer.ours.tests[i][0], writer.theirs.tests[j][0]
            _beside(ours, theirs, votes, members)
            joined = [theirs[2]] if theirs[0] == 'op' and theirs[2] and _told(theirs[2]) else []
            while joined:  # (one of the tests the target joins is the C's)
                side = joined.pop()
                if side[1] in '|&':
                    joined += side[2:4]
                elif ours[0] == 'op':
                    _beside(ours[2], side[2], votes, members)
        elif i in writer.ours.calls and j in writer.theirs.calls:
            for n in writer.passed.get(j, ()):
                _beside(writer.ours.calls[i].get(n), writer.theirs.calls[j].get(n), votes, members)
    return votes, members


def _widths(flow):
    """{parameter: how the target loads it from its home on the caller's stack}"""
    return {(base[1] + offset) // 4: (size, signed) for (size, signed, real), base, offset in flow.loads.values()
            if base[0] == 'frame' and base[1] + offset >= 16 and not real}


def _reads(value, into):
    if isinstance(value, tuple) and value:
        if value[0] == 'param':
            into.add(value[1])
        else:
            for part in value[1:]:
                _reads(part, into)


def _member_at(writer, pointer, member):
    """The offset of a member of the record a global points to, by the record's own fields, or None."""
    held = re.search(rf'\b(?:struct\s+)?({NAME})\s*\*\s*(?:const\s+)?{re.escape(pointer)}\s*;', writer.code + writer.header)
    record = held and re.search(rf'\{{([^{{}}]*)\}}\s*{held[1]}\s*;|\bstruct\s+{held[1]}\s*\{{([^{{}}]*)\}}', writer.code + writer.header)
    at = 0
    for field in (record[1] or record[2] or '').split(';') if record else ():
        m = re.fullmatch(rf'\s*(?:(unsigned|signed)\s+)?({NAME})\s+({NAME}(?:\s*,\s*{NAME})*)\s*', field)
        size = SIZES.get(m[2]) if m else None
        if size is None:
            return None  # (an array, a nested record: nothing here needs more than a colour's or a point's)
        for name in re.findall(NAME, m[3]):
            at = -(-at // size) * size
            if name == member:
                return at
            at += size
    return None


def rearranged(writer):
    """[source] with the target's parameter list, or [] where the two have the same."""
    if not writer.signature or not writer.signature[2]:
        return []
    lo, hi = writer.signature[3]
    named, texts = writer.signature[2], [t.strip() for t in writer.source[lo:hi].split(',')]
    have = {key[1]: name for key, name in places(named).items() if key[0] == 'param'}
    if len(texts) != len(named) or len(have) != len(named):  # (floats go by registers of their own)
        return []
    votes, members = _votes(writer)
    widths = _widths(writer.theirs)
    text = dict(zip([name for name, _ in named], texts))
    at, taken = {}, {}
    for n, name in sorted(have.items(), key=lambda one: -max(votes[one[0]].values(), default=0)):
        for to, _ in votes[n].most_common():
            if to not in taken:
                at[name], taken[to] = to, text[name]
                break
    edits, used = [], {*text}
    body = writer.code[writer.span[0]:writer.span[1]]
    for value, found in members.items():
        to = found.most_common(1)[0][0]
        if to in taken:
            continue
        pointer = value[2][2][1]
        if not isinstance(pointer, str):
            pointer = writer.name_at(pointer)
        for m in re.finditer(rf'\b{re.escape(pointer)}\s*->\s*({NAME})\b(?!\s*(?:\[|->|\.))', body):
            if _member_at(writer, pointer, m[1]) == value[3]:
                name = m[1] if m[1] not in used and not re.search(rf'(?<![\w>.]){re.escape(m[1])}\b', body) else f'arg{to}'
                taken.setdefault(to, f'{TYPES.get(widths.get(to), "int")} {name}')
                edits.append((writer.span[0] + m.start(), writer.span[0] + m.end(), taken[to].split()[-1]))
    for name in text:  # (one the votes say nothing of stays where it is when that is free, else goes last)
        if name not in at:
            n = next(n for n, other in have.items() if other == name)
            taken[n if n not in taken else max(taken) + 1] = text[name]
    read = set()
    for value in [s[3] for s in writer.theirs.stores.values()] + [t[0] for t in writer.theirs.tests.values()] + [s[1] for s in writer.theirs.loads.values()]:
        _reads(value, read)
    count = max([*taken, *(n for n in widths if n < MOST)]) + 1
    if count > MOST or not all(n in taken or n in widths or n in read for n in range(count)):
        return []  # (a position nothing reads: a word above the frame that is no parameter)
    listed = [taken.get(n) or f'{TYPES.get(widths.get(n), "int")} arg{n}' for n in range(count)]
    if listed == texts:
        return []
    return [replace(writer.source, sorted([(lo, hi, ', '.join(listed)), *edits]))]


def _truth(writer, value):
    """A value the target tests against zero, as a condition: what `a || b` is computed to without a branch is written as `a || b`."""
    if value[1] in '|&':
        return (' || ' if value[1] == '|' else ' && ').join(_truth(writer, side) for side in value[2:4])
    side = value[2]
    if side[0] == 'op' and side[1] == '^':
        packed = side[2]
        if packed[0] == 'op' and packed[1] == '&' and packed[3] in (('int', 0xff), ('int', 0xffff)) and packed[2][0] == 'param':
            packed = packed[2]  # (a narrow parameter is masked by its type)
        return f'{writer._part(packed)} {value[1]} {writer._part(side[3])}'
    return writer._part(side) if value[1] == '!=' else f'{writer._part(side)} == 0'


def _told(value):
    """Whether a value is 0 or 1 made from another without a branch, or what joins two such."""
    if value[0] != 'op':
        return False
    if value[1] in '|&':
        return all(_told(side) for side in value[2:4])
    return value[1] in ('==', '!=') and value[3] == ('int', 0)


def tests(writer):
    """[[writes the condition of an `if` as the target computes it]] where that joins more tests than the C's."""
    out = []
    for i, j in sorted(writer.body.pairs.items()):
        if i not in writer.ours.tests or j not in writer.theirs.tests or i not in writer.lines:
            continue
        ours, theirs = writer.ours.tests[i][0], writer.theirs.tests[j][0]
        value = theirs[2] if theirs[0] == 'op' and theirs[1] in ('==', '!=') and theirs[3] == ('int', 0) else None
        if value is None or shape(ours) == shape(theirs) or not (value[0] == 'op' and value[1] in '|&' and _told(value)):
            continue
        n = writer.lines[i]
        m = re.fullmatch(r'(\s*(?:\}?\s*else\s+)?if\s*\()(.*)(\)\s*\{?\s*)', writer.text[n - 1])
        if m:
            at = writer.starts[n - 1] + len(m[1])
            end = at + len(m[2])
            out.append([lambda value=value, at=at, end=end: [(at, end, _truth(writer, value))]])
    return out
