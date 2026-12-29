"""A condition of a look-alike that the function doesn't test (app/twin_adapt.py).

A donor with one guard more than the target leaves it in the middle of an `&&` chain: no statement of its own, so dropping
lines (twin_evidence.Statements.extra) never reaches it (a 91% look-alike stayed at 400 with ten guard calls where the
target has nine; without the one it is exact).
"""
from __future__ import annotations

import re

from ..forks import csource
from . import regional_adapt

CONDITION = re.compile(r'\b(?:if|while)\s*\(')
LIMIT = 6  # sources a round


def _operands(code, opening):
    """[(start, end, operator before)] of the top-level `&&`/`||` operands of the parenthesis at `opening`."""
    depth, at, parts, start, operator = 0, opening, [], opening + 1, None
    while at < len(code):
        char = code[at]
        depth += (char in '([') - (char in ')]')
        if depth == 0:
            parts.append((start, at, operator))
            break
        if depth == 1 and code[at:at + 2] in ('&&', '||'):
            parts.append((start, at, operator))
            start, operator, at = at + 2, code[at:at + 2], at + 1
        at += 1
    return parts if len({p[2] for p in parts[1:]}) == 1 else []  # (a mix of both binds otherwise than it reads)


def sources(source, function, callees):
    """`source` without one operand that calls one of `callees` (names the function calls more often than the target)."""
    span = csource.find(source, function)
    if not span or not callees:
        return []
    code = regional_adapt._code_only(source)
    called = re.compile(rf'\b(?:{"|".join(map(re.escape, sorted(callees)))})\s*\(')
    out = []
    for found in CONDITION.finditer(code, span[0], span[1]):
        parts = _operands(code, found.end() - 1)
        for k, (start, end, _) in enumerate(parts):
            if not called.search(code, start, end):
                continue
            # with the operator that joins it: the one before it, or for the first the one after
            lo, hi = (parts[k - 1][1], end) if k else (start, parts[1][0])
            left, right = source[:lo].rstrip(' '), source[hi:].lstrip(' ')
            out.append(left + (' ' if k and right[:1] != ')' else '') + right)
    return list(dict.fromkeys(out))[:LIMIT]
