"""A look-alike that returns a value where the function returns none (app/twin_adapt.py).

The donor guards its body with a test and returns 4 or 0; the function runs the body always and returns nothing. Dropping
the guard leaves `s32 f(void)` with its two returns, whose constants the target never loads (a fit stayed at 100 with all
else right). Offered only where no path of the target leaves a constant or anything computed in the result registers.
"""
from __future__ import annotations

import re

from ..forks import csource
from . import regional_adapt


def returns_nothing(flow):
    """Whether every return of the target hands back what a call left there, or nothing it set."""
    return bool(flow.returns) and all(value is None or value[0] == 'call' for pair in flow.returns.values() for value in pair)


def source(written, name):
    """`written` with `name` returning void, or None when it already does or its definition can't be read."""
    span = csource.find(written, name)
    if not span:
        return None
    code = regional_adapt._code_only(written)
    definition = re.compile(rf'(?m)^[ \t]*((?:static[ \t]+)?)([A-Za-z_][\w \t]*?[\w*])([ \t]+\**){re.escape(name)}\s*\(')
    found = definition.search(code, span[0], span[1])
    if not found or written[found.start(2):found.end(3)].split() == ['void']:
        return None
    edits = [(found.start(2), found.end(3), 'void ')]
    for one in re.finditer(r'\breturn\b\s*([^;]+);', code[found.end():span[1]]):
        start, end = found.end() + one.start(), found.end() + one.end()
        value = written[found.end() + one.start(1):found.end() + one.end(1)]
        calls = re.search(r'\b(?!sizeof\b)[A-Za-z_]\w*\s*\(|\)\s*\(', value)  # (what it does besides stays)
        edits.append((start, end, f'{{ {value}; return; }}' if calls else 'return;'))
    for start, end, text in reversed(edits):
        written = written[:start] + text + written[end:]
    # its own prototype, when it has one before the definition
    return re.sub(rf'(?m)^((?:extern[ \t]+|static[ \t]+)?)(?!void\b)[A-Za-z_]\w*([ \t]+\**){re.escape(name)}(\s*\([^;{{]*\)\s*;)',
                  rf'\1void {name}\3', written)
