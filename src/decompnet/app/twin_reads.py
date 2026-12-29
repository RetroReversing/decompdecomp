"""A test a look-alike makes on a value itself, where the function makes it on what that value points at, or the other way
round (app/twin_adapt.py).

A donor tests `buttons & 0x800`; the function tests a member of the record its own global points at, `bnez` where the donor
had `beqz`. Renaming put the global where the donor's word was and the instructions nearly line up, so the fit kept
`if (node & 0x20)` (360): another program. Each half is read from the target's own instructions: a load through that global
which this C doesn't make, and a branch of the opposite sense before the same instruction.
"""
from __future__ import annotations

import re
from collections import Counter

from ..forks import csource
from . import regional_adapt
from .twin_bases import _value

LOAD_TYPES = {32: 's8', 33: 's16', 35: 's32', 36: 'u8', 37: 'u16'}
OPPOSITE = {4: 5, 5: 4, 6: 7, 7: 6, 20: 21, 21: 20, 22: 23, 23: 22}  # beq/bne, blez/bgtz and their likely forms
LIMIT = 4


def members(body, target, flow, name, name_at, resolve):
    """`body.source` reading a member through a global where the target does, at one of the places that name the global."""
    span = csource.find(body.source, name)
    if not span:
        return []
    ours = {(_value(base, resolve), offset) for _, base, offset in body.flow.loads.values()}
    code = regional_adapt._code_only(body.source)
    start = code.find('{', span[0])
    out = []
    for j, (_, base, offset) in sorted(flow.loads.items()):
        kind = LOAD_TYPES.get(target.words[j] >> 26)
        if not kind or base[0] != 'load' or base[2][0] != 'address' or base[3] != 0 or offset <= 0 \
                or (_value(base, resolve), offset) in ours:
            continue
        symbol = base[2][1]
        symbol = name_at(symbol + base[2][2]) if isinstance(symbol, int) else symbol
        # read in an expression: not assigned, not already reached through
        for found in re.finditer(rf'(?<![\w.>&]){re.escape(symbol)}\b(?!\s*(?:=(?!=)|\[|->|\())', code[start:span[1]]):
            lo, hi = start + found.start(), start + found.end()
            out.append(f'{body.source[:lo]}*({kind} *) ((s8 *) {symbol} + {offset:#x}){body.source[hi:]}')
    return list(dict.fromkeys(out))[:LIMIT]


def direct(body, flow, name):
    """`body.source` comparing or passing a pointer itself where it reads through it: for each offset this C loads more often
    than the target does (the donor tests `orig->next`, the function `orig`), one place at a time."""
    span = csource.find(body.source, name)
    if not span:
        return []
    ours = Counter(offset for _, base, offset in body.flow.loads.values() if base[0] != 'frame')
    wanted = Counter(offset for _, base, offset in flow.loads.values() if base[0] != 'frame')
    code = regional_adapt._code_only(body.source)
    start = code.find('{', span[0])
    out = []
    for offset in sorted(offset for offset, count in ours.items() if offset > 0 and count > wanted[offset]):
        number = rf'(?:0x0*{offset:x}|{offset})'
        # `(*(T *)((char *)p + 0x38))`, its `p` a name or one cast of a name's member
        for found in re.finditer(rf'\(\*\([\w ]+[\s*]*\*\s*\)\s*\(\(\s*(?:char|s8|u8)\s*\*\s*\)\s*(\w+|\(\w+(?:->\w+)*\))\s*\+\s*(?i:{number})\)\)',
                                 code[start:span[1]]):
            lo, hi = start + found.start(), start + found.end()
            out.append(body.source[:lo] + body.source[start + found.start(1):start + found.end(1)] + body.source[hi:])
    return out[:LIMIT]


def negated(body, target, lines):
    """`body.source` with an `if` negated whose branch the target takes the other way, before the same kind of instruction."""
    text, code = body.source.split('\n'), regional_adapt._code_only(body.source).split('\n')
    starts = [0]
    for line in text:
        starts.append(starts[-1] + len(line) + 1)
    out = []
    for i, word in enumerate(body.words):
        ours = word >> 26
        # a branch the target takes the other way lines up with nothing: it stands as far past the last pair as ours does
        near = next((k for k in range(i, max(i - 4, -1), -1) if k in body.pairs), None)
        if ours not in OPPOSITE or i not in lines or near is None:
            continue
        j = body.pairs[near] + i - near
        if i + 2 >= len(body.words) or j + 2 >= len(target.words) or target.words[j] >> 26 != OPPOSITE[ours] \
                or body.words[i + 2] >> 26 != target.words[j + 2] >> 26:
            continue
        line = lines[i]
        found = re.search(r'\bif\s*\(', code[line - 1])
        if not found:
            continue
        depth, at = 0, found.end() - 1
        for end in range(at, len(code[line - 1])):
            depth += (code[line - 1][end] == '(') - (code[line - 1][end] == ')')
            if not depth:
                lo, hi = starts[line - 1] + at + 1, starts[line - 1] + end
                out.append(f'{body.source[:lo]}!({body.source[lo:hi]}){body.source[hi:]}')
                break
    return list(dict.fromkeys(out))[:LIMIT]
