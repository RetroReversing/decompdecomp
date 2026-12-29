"""A look-alike reaching memory through another pointer than the function does (app/twin_adapt.py).

The donor computes `p3 - p1` where the function computes `p3 - p2`, or stores through the record a global points to where
the function stores through the global's own pointer: the instructions line up, only the base register differs, and no
rename of symbols reaches it (a fitted cross product stayed at 47, a two-store function at 10). Where the target's base
holds another value than ours, the pointer names on that line are exchanged for the function's other pointers.
"""
from __future__ import annotations

import re

from ..forks import csource
from . import regional_adapt

# how this C reaches memory: `M2C_FIELD(p, ..`, `p[i]`, `p->m`, `*p`
BASES = re.compile(r'M2C_FIELD\(\s*([A-Za-z_]\w*)\s*,|\b([A-Za-z_]\w*)\s*(?:\[|->)')
LIMIT = 8  # sources a round


def _value(expr, resolve):
    """A Flow expression with a symbol and its address spelt alike, and nothing that only says where it was computed."""
    if not isinstance(expr, tuple) or not expr:
        return expr
    if expr[0] == 'address':
        found = expr[1] if isinstance(expr[1], int) else resolve(expr[1])
        return ('address', expr[1] if found is None else (found + expr[2]) & 0xffffffff)
    if expr[0] in ('call', 'phi', 'def'):
        return (expr[0],)
    return tuple(_value(part, resolve) for part in expr)


def differing(body, target, flow, lines, resolve):
    """The C lines of loads and stores whose aligned instruction reaches the same offset from another value."""
    out = []
    for i, j in sorted(body.pairs.items()):
        if body.words[i] >> 26 != target.words[j] >> 26 or i not in lines:
            continue
        for ours, theirs in ((body.flow.loads, flow.loads), (body.flow.stores, flow.stores)):
            if i in ours and j in theirs and ours[i][2] == theirs[j][2] \
                    and _value(ours[i][1], resolve) != _value(theirs[j][1], resolve):
                out.append(lines[i])
    return list(dict.fromkeys(out))


def _parameters(source, span):
    found = re.match(r'[^(]*\(([^)]*)\)', source[span[0]:span[1]])
    return [name[1] for part in found[1].split(',') if (name := re.search(r'([A-Za-z_]\w*)\s*$', part)) and name[1] != 'void'] \
        if found else []


def _held(lines, bare, old, new, wanted, first, named):
    """The same exchange where `old` was loaded through `new`, a global the compiler must not read again: `new` is read into
    a local first, and both the load of `old` and the lines `wanted` go through it (`p = D; q = p->next; p->a = 0;`)."""
    loads = re.compile(rf'^\s*{old}\s*=[^=].*\b{new}\b')
    for n in range(first, len(bare)):
        if loads.match(bare[n]):
            break
    else:
        return None
    opening = next((k for k in range(first, len(bare)) if '{' in bare[k]), None)
    if opening is None or opening >= n:
        return None
    out = [named.sub('twin_held', line) if k + 1 in wanted else line for k, line in enumerate(lines)]
    indent = lines[n][:len(lines[n]) - len(lines[n].lstrip())]
    out[n] = f'{indent}twin_held = {new};\n' + re.sub(rf'\b{new}\b', 'twin_held', lines[n], count=1)
    out[opening] += '\n    void *twin_held;'
    return '\n'.join(out)


def exchanges(source, function, numbers):
    """`source` with, on the lines `numbers` (1-based), one pointer exchanged for another the function reaches memory by: on
    all of those lines that name it, then on one line at a time."""
    span = csource.find(source, function)
    if not span or not numbers:
        return []
    code = regional_adapt._code_only(source)
    pointers = list(dict.fromkeys([*_parameters(source, span),
                                   *(m[1] or m[2] for m in BASES.finditer(code, code.find('{', span[0]), span[1]))]))
    lines = source.split('\n')
    bare = code.split('\n')
    together, alone = [], []
    for old in pointers:
        named = re.compile(rf'(?<![\w.>]){old}\b(?!\s*\()')
        here = [n for n in numbers if 0 < n <= len(lines) and named.search(bare[n - 1])]
        for new in pointers:
            if new == old or not here:
                continue

            def swapped(wanted, named=named, new=new):
                return '\n'.join(named.sub(new, line) if n in wanted else line for n, line in enumerate(lines, 1))
            together.append(swapped(set(here)))
            if held := _held(lines, bare, old, new, set(here), code[:span[0]].count('\n'), named):
                together.append(held)
            if len(here) > 1:
                alone.extend(swapped({n}) for n in here)
    return list(dict.fromkeys([*together, *alone]))[:LIMIT]
