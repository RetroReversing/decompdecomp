"""An element of a local array the target stores a constant into and this C never sets (app/twin_adapt.py).

A donor sets two of three coordinates, and the function the third as well: twin_evidence.Statements.missing leaves stores
into the frame alone, since a spill looks like them. A local array says which frame offsets are the program's: the elements
the source already stores say where it starts (a fitted `vec[0] = vec[1] = 0` lacked `vec[2] = 16384.0f`, at 300).
"""
from __future__ import annotations

import re
from collections import Counter

from ..forks import csource
from . import regional_adapt

SIZES = {'f32': 4, 's32': 4, 'u32': 4, 'int': 4, 'float': 4, 's16': 2, 'u16': 2, 's8': 1, 'u8': 1}
ARRAY = re.compile(r'^\s*(\w+)\s+(\w+)\s*\[\s*(\d+|0x[0-9A-Fa-f]+)\s*\]\s*;', re.M)
ELEMENT = re.compile(r'^\s*(\w+)\s*\[\s*(\d+|0x[0-9A-Fa-f]+)\s*\]\s*=[^=]')


def sources(body, target, flow, lines, name, text):
    """`body.source` with each such element written after the line of the last element store before it. `text(value, kind)`
    spells a constant."""
    span = csource.find(body.source, name)
    if not span:
        return []
    source = body.source.split('\n')
    arrays = {m[2]: (m[1], int(m[3], 0)) for m in ARRAY.finditer(regional_adapt._code_only(body.source), *span) if m[1] in SIZES}
    origins, anchor = {}, {}
    for i, j in sorted(body.pairs.items()):
        theirs = flow.stores.get(j)
        found = ELEMENT.match(source[lines[i] - 1]) if i in lines and i in body.flow.stores else None
        if not found or theirs is None or theirs[1][0] != 'frame' or found[1] not in arrays:
            continue
        start = theirs[1][1] + theirs[2] - int(found[2], 0) * SIZES[arrays[found[1]][0]]
        origins.setdefault(found[1], Counter())[start] += 1
        anchor[found[1]] = max(anchor.get(found[1], 0), lines[i])
    paired, edits = set(body.pairs.values()), []
    for j, ((size, _), base, offset, value) in sorted(flow.stores.items()):
        if j in paired or base[0] != 'frame' or value is None or value[0] not in ('int', 'float'):
            continue
        for array, starts in origins.items():
            kind, count = arrays[array]
            at, rest = divmod(base[1] + offset - starts.most_common(1)[0][0], SIZES[kind])
            if rest or size != SIZES[kind] or not 0 <= at < count \
                    or re.search(rf'\b{array}\s*\[\s*(?:{at}|{at:#x})\s*\]\s*=[^=]', body.source):
                continue
            number = target.words[j] >> 26 == 57  # swc1: the constant is a float whatever the array is declared
            written = text(value[1], 'float' if number else None)
            if written:
                element = f'*(f32 *) &{array}[{at}]' if number and kind not in ('f32', 'float') else f'{array}[{at}]'
                edits.append((anchor[array], f'{element} = {written};'))
    if not edits:
        return []

    def written_(chosen):
        out = list(source)
        for line, statement in sorted(chosen, reverse=True):
            indent = out[line - 1][:len(out[line - 1]) - len(out[line - 1].lstrip())]
            out.insert(line, indent + statement)
        return '\n'.join(out)
    return list(dict.fromkeys([written_(edits), *(written_([edit]) for edit in edits[:4])]))


LOCAL = re.compile(r'^[ \t]*(?!return\b|goto\b|else\b)(?:(?:volatile|const|unsigned|signed|struct|union)\s+)*[A-Za-z_]\w*(?:\s+|\s*\*+\s*)'
                   r'(\w+)\s*(?:\[[^\]\n]*\])*[ \t]*;[ \t]*\n', re.M)


def unused(source, name):
    """`source` without the locals nothing names: a donor's padding, or what a fit left behind. All of them together, then
    one at a time. Only worth a compile where the stack frames differ."""
    span = csource.find(source, name)
    if not span:
        return []
    code = regional_adapt._code_only(source)
    opening = code.find('{', span[0])
    cuts = [m.span() for m in LOCAL.finditer(code, opening, span[1]) if len(re.findall(rf'\b{m[1]}\b', code[opening:span[1]])) == 1
            and 'volatile' not in m[0]]

    def without(chosen):
        out = source
        for lo, hi in reversed(chosen):
            out = out[:lo] + out[hi:]
        return out
    return list(dict.fromkeys([without(cuts), *(without([cut]) for cut in cuts[:4])])) if cuts else []
