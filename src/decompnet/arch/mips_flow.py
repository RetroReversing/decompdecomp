"""What a MIPS body computes, followed through its branches: the expression each store writes, each call passes and each branch tests.

`mips_values` reads the constants and copies of straight code; this keeps whole expressions, across labels where every path
brings the same one, so a statement can be written from the instructions alone (app/twin_statements.py). An expression is
a tuple:

    ('int', n)  ('float', bits)  ('address', symbol or address, addend)  ('frame', offset from the caller's $sp)
    ('param', n)  ('fparam', register)  ('load', (size, signed, float), base, offset)  ('call', index of the jal, float)
    ('op', C operator, a, b)  ('cast', C type, a)  and ('phi', index, register) or ('def', index) for what has no one spelling

Shifts, adds and subtracts of one value are one product (`((x << 1) + x) << 2` is `x * 12`), as the C had it."""
from __future__ import annotations

import re
from collections import deque
from copy import copy

from .mips_values import BRANCHES, HI16, LO16, _signed

LOADS = {32: (1, True, False), 33: (2, True, False), 35: (4, True, False), 36: (1, False, False), 37: (2, False, False),
         49: (4, True, True), 53: (8, True, True)}
STORES = {40: (1, False), 41: (2, False), 43: (4, False), 57: (4, True), 61: (8, True)}
LIKELY = {20, 21, 22, 23}
BIG = 48  # nodes of an expression, at most: past that it is a value of its own
CALLER_SAVED = {*range(1, 16), 24, 25, 31}
FLOATS = 32  # float register f is register FLOATS + f of a state


def _size(value):
    return 1 + sum(_size(v) for v in value if isinstance(v, tuple) and v and isinstance(v[0], str)) if isinstance(value, tuple) else 1


def _factor(value):
    """(what is scaled, by how much)"""
    if value[0] == 'op' and value[1] == '*' and value[3][0] == 'int':
        return value[2], value[3][1]
    return value, 1


def _times(value, by):
    inner, had = _factor(value)
    if inner[0] == 'int':
        return ('int', inner[1] * had * by & 0xffffffff)
    return ('op', '*', inner, ('int', had * by)) if had * by != 1 else inner


def _wide(n):
    return n - (1 << 32) if n & 0x80000000 else n


def add(a, b):
    if a[0] == 'int' and b[0] != 'int':
        a, b = b, a
    if b[0] == 'int':
        step = _wide(b[1])
        if step == 0:
            return a
        if a[0] == 'int':
            return ('int', a[1] + step & 0xffffffff)
        if a[0] == 'frame':
            return ('frame', a[1] + step)
        if a[0] == 'address':
            return ('address', a[1], a[2] + step)
        if a[0] == 'op' and a[1] == '+' and a[3][0] == 'int':
            return add(a[2], ('int', _wide(a[3][1]) + step & 0xffffffff))
        return ('op', '+', a, ('int', step & 0xffffffff))
    (x, m), (y, n) = _factor(a), _factor(b)
    if x == y:
        return _times(x, m + n)
    if a[0] == 'op' and a[1] == '+' and a[3][0] == 'int':  # the constant last: `(p + 4) + i` is `p[i]` four bytes on
        return add(add(a[2], b), a[3])
    if b[0] == 'op' and b[1] == '+' and b[3][0] == 'int':
        return add(add(a, b[2]), b[3])
    return ('op', '+', a, b)


def subtract(a, b):
    if b[0] == 'int':
        return add(a, ('int', -b[1] & 0xffffffff))
    (x, m), (y, n) = _factor(a), _factor(b)
    if x == y and m != n and x[0] != 'int':
        return _times(x, m - n)
    return ('op', '-', a, b)


def _placed(value, ref):
    """The address a `%lo` completes in a register: `lui $at, %hi(T); addu $at, $at, i; lw r, %lo(T)($at)` reads `T + i`."""
    if value[0] == 'op' and value[1] == '+':
        for one, other in (value[2:4], value[3:1:-1]):
            if one[0] == 'high':
                return ('op', '+', other, ('address', ref[1], ref[2]))
    return ('address', ref[1], ref[2])


def _merges(value):
    """The merges a value is made of."""
    if not isinstance(value, tuple):
        return []
    return [value] if value and value[0] == 'phi' else [m for v in value for m in _merges(v)]


def _with(value, once):
    """`value` with the merges `once` settles ({(where, register): value}) replaced, inside it too."""
    if not isinstance(value, tuple):
        return value
    if value and value[0] == 'phi':
        return once.get(value[1:], value)
    return tuple(_with(v, once) for v in value)


class Flow:
    """`loads`: {index: ((size, signed, float), base, offset)}; `stores`: {index: ((size, float), base, offset, value)}; `calls`: {index: {argument: value}} ($a0-$a3 0-3, the stack's
    from 4, 'f12'/'f14'); `tests`: {index of a conditional branch: (condition it is taken on, where it goes)}; `defined`:
    {index: (register, value)}; `returns`: {index of the jr: $v0, $f0}."""

    big = BIG

    def __init__(self, words, refs, own=None):
        """`refs`: {index: (relocation type, symbol or address, addend)}; `own`: the function's address, or its name in an object."""
        self.words, self.refs, self.own = words, refs, own
        self.settled = {}  # {(where paths meet, register): the one value all of them bring}
        for _ in range(4):
            self._walk()
            once = self._agreed()
            if not once:
                break
            self.settled = {k: _with(v, once) for k, v in {**self.settled, **once}.items()}

    def _walk(self):
        words = self.words
        self.loads, self.stores, self.calls, self.tests, self.defined, self.returns = {}, {}, {}, {}, {}, {}
        self.before = [None] * (len(words) + 1)
        self.paths, self.split = {}, {}
        self.switches = {}  # {index of a jump through a table: what its arms start with}
        entry = {0: ('int', 0), 29: ('frame', 0), 31: ('def', -1), **{r: ('param', r - 4) for r in range(4, 8)},
                 **{FLOATS + r: ('fparam', r) for r in (12, 14)}}
        queue = deque([0])
        self.before[0] = entry
        steps = 0
        while queue and steps < 60 * len(words) + 200:
            steps += 1
            at = queue.popleft()
            for there, state in self._run(at):
                if 0 <= there < len(words) and self._join(there, at, state) and there not in queue:
                    queue.append(there)
            if not queue:  # a switch's arms: they start with what the registers hold at the jump before them
                missed = next((i for i in range(len(words)) if self.before[i] is None and i not in self._slots()), None)
                if missed is not None:
                    jump = max((i for i in self.switches if i < missed), default=None)
                    self.before[missed] = dict(self.switches[jump]) if jump is not None else {
                        0: ('int', 0), 29: next((s[29] for s in self.before if s and s.get(29, (0,))[0] == 'frame' and s[29][1] < 0), ('frame', 0))}
                    queue.append(missed)

    def _agreed(self):
        """{(where paths meet, register): value} of what was kept apart there although every path brings one value: an outer loop's
        counter at the head of the inner loop, that the first way round still had as its start."""
        found = {}
        for at, keys in self.split.items():
            for key in keys:
                values = {p.get(key) for p in self.paths[at].values()} - {('phi', at, key)}
                if len(values) == 1 and None not in values:
                    found[at, key] = values.pop()
        for value in {m for v in self.settled.values() for m in _merges(v)}:  # (one that settling another undid: nothing makes it any more)
            now = (self.before[value[1]] or {}).get(value[2], value)
            if value[2] not in self.split.get(value[1], ()) and value not in _merges(now):
                found[value[1:]] = now
        return {k: v for k, v in found.items() if v[0] != 'phi' or v[1:] not in found}

    def _slots(self):
        if not hasattr(self, '_delay'):
            self._delay = {i + 1 for i, w in enumerate(self.words) if self._jumps(w)}
        return self._delay

    @staticmethod
    def _jumps(word):
        op = word >> 26
        return op in BRANCHES or op in (2, 3) or op == 17 and word >> 21 & 31 == 8 or op == 0 and word & 63 in (8, 9)

    def _join(self, at, came, state):
        """Whether the state before `at` changed, with `came` (an instruction that goes there) now bringing `state`."""
        paths = self.paths.setdefault(at, {})
        if paths.get(came) == state:
            return False
        paths[came] = state
        split = self.split.setdefault(at, set())  # (what two paths disagreed on once stays apart, so this ends)
        if len(paths) == 1 and not split:
            joined = {key: self.settled.get((at, key), value) for key, value in state.items()}
        else:
            joined = {}
            for key in set.intersection(*(set(p) for p in paths.values())):
                values = [p[key] for p in paths.values()]
                if (at, key) in self.settled:
                    joined[key] = self.settled[at, key]
                elif key in split or any(v != values[0] and v != ('phi', at, key) for v in values):
                    split.add(key)
                    joined[key] = ('phi', at, key)
                else:
                    joined[key] = values[0]
        changed = joined != self.before[at]
        self.before[at] = joined
        return changed

    def _run(self, at):
        """[(successor, state)] of the instruction at `at` (with its delay slot when it jumps)."""
        state = dict(self.before[at])
        word = self.words[at]
        op, rs, rt = word >> 26, word >> 21 & 31, word >> 16 & 31
        if not self._jumps(word):
            self._step(at, state)
            return [(at + 1, state)]
        goes = at + 1 + _signed(word)
        condition = None
        if op in (4, 5, 20, 21):
            a, b = state.get(rs, ('def', at)), state.get(rt, ('def', at))
            same = op in (4, 20)
            condition = None if rs == rt else self._compare(a, b, same)
            if rs == rt and same:
                condition = ('int', 1)
        elif op in (6, 22, 7, 23):
            condition = ('op', '<=' if op in (6, 22) else '>', state.get(rs, ('def', at)), ('int', 0))
        elif op == 1:
            condition = ('op', '<' if rt in (0, 2, 16, 18) else '>=', state.get(rs, ('def', at)), ('int', 0))
        elif op == 17:
            condition = state.get('fcc', ('def', at))
            if not word >> 16 & 1:
                condition = negated(condition)
        likely = op in LIKELY or op == 1 and rt in (2, 3) or op == 17 and bool(word >> 17 & 1)
        after = dict(state)
        if at + 1 < len(self.words):
            self._step(at + 1, after)
        if condition is not None:
            self.tests[at] = (condition, goes)
            if condition == ('int', 1):
                return [(goes, after)]
            return [(goes, after), (at + 2, state if likely else after)]
        if op == 2:
            goes = self._inside(at, word)
            return [] if goes is None else [(goes, after)]
        if op == 3 or op == 0 and word & 63 == 9:
            passed = {n: after.get(4 + n) for n in range(4)}
            passed.update({f'f{r}': after.get(FLOATS + r) for r in (12, 14)})
            sp = after.get(29)
            if sp and sp[0] == 'frame':
                passed.update({(off - sp[1]) // 4: v for (kind, off), v in ((k, v) for k, v in after.items() if isinstance(k, tuple))
                               if kind == 'slot' and 16 <= off - sp[1] < 48})
            self.calls[at] = passed
            for r in [*CALLER_SAVED, *range(FLOATS, FLOATS + 20), 'fcc']:
                after.pop(r, None)
            after[2], after[FLOATS] = ('call', at, False), ('call', at, True)
            return [(at + 2, after)]
        if op == 0 and rs == 31:
            self.returns[at] = (after.get(2), after.get(FLOATS))
        elif op == 0:
            self.switches[at] = after
        return []

    def way_out(self, at, taken):
        """The stores between one side of the test at `at` and the return, in order, or None when a call or another test is on
        the way. What the paths out share is one copy in the code: only following one of them says what it stores."""
        path = copy(self)
        path.stores, path.loads, path.calls, path.tests, path.defined, path.returns = {}, {}, {}, {}, {}, {}
        path.before = {at: self.before[at]}
        sides = path._run(at)
        if len(sides) != 2:
            return None
        word = self.words[at]
        if not taken or not (word >> 26 in LIKELY or word >> 26 == 1 and word >> 17 & 1 or word >> 26 == 17 and word >> 17 & 1):
            path.stores.clear()  # (a slot both sides run is before the test)
        at, state = sides[0 if taken else 1]
        for _ in range(48):
            if path.calls or len(path.tests) > 1 or not 0 <= at < len(self.words):
                return None
            path.before = {at: state}
            sides = path._run(at)
            if path.returns:
                return list(path.stores.values())
            if len(sides) != 1:
                return None
            at, state = sides[0]
        return None

    def _inside(self, at, word):
        """Where in the body a `j` goes, or None for another function's."""
        ref, low = self.refs.get(at), (word & 0x3ffffff) << 2
        if isinstance(self.own, int):
            to = (ref[1] + ref[2] if ref else low) - (self.own if ref else self.own & 0xfffffff)
        else:
            to = low if ref and (ref[1] == self.own or not re.fullmatch(r'[A-Za-z_]\w*', str(ref[1]))) else -1
        return to // 4 if 0 <= to < 4 * len(self.words) else None

    @staticmethod
    def _compare(a, b, same):
        """What `beq` (`bne`) is taken on: a set-on-less-than beside zero is the comparison itself."""
        if a == ('int', 0):
            a, b = b, a
        if b == ('int', 0) and a[0] == 'op' and a[1] in ('<', '>=', '==', '!=', '>', '<='):
            return negated(a) if same else a
        return ('op', '==' if same else '!=', a, b)

    def _step(self, i, state):
        word, ref = self.words[i], self.refs.get(i)
        op, rs, rt, rd, funct = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31, word & 63

        def get(register):
            return state.get(register) or ('def', i, register)

        def put(register, value):
            if register == 0:
                return
            if _size(value) > self.big:
                value = ('def', i)
            state[register] = value
            self.defined[i] = (register, value)

        here = _signed(word)
        if op == 15:
            put(rt, ('high', ref[1]) if ref and ref[0] == HI16 else ('int', (word & 0xffff) << 16))
        elif op in (8, 9):
            put(rt, _placed(get(rs), ref) if ref and ref[0] == LO16 else add(get(rs), ('int', here & 0xffffffff)))
        elif op in (12, 13, 14):
            a, b = get(rs), ('int', word & 0xffff)
            if a[0] == 'int':
                put(rt, ('int', {12: a[1] & b[1], 13: a[1] | b[1], 14: a[1] ^ b[1]}[op]))
            else:
                put(rt, ('op', {12: '&', 13: '|', 14: '^'}[op], a, b) if b[1] or op == 12 else a)
        elif op in (10, 11):
            a = get(rs)
            put(rt, ('op', '<', a if op == 10 else ('cast', 'unsigned int', a), ('int', here & 0xffffffff)))
        elif op in LOADS:
            base, offset = (_placed(get(rs), ref), 0) if ref and ref[0] == LO16 else (get(rs), here)
            if base[0] == 'op' and base[1] == '+' and base[3][0] == 'int':
                base, offset = base[2], offset + _wide(base[3][1])
            self.loads[i] = (LOADS[op], base, offset)
            slot = ('slot', base[1] + offset) if base[0] == 'frame' else None
            if slot and slot in state:
                value = state[slot]
            elif slot and slot[1] >= 0:
                value = ('param', slot[1] // 4)
            else:
                value = ('load', LOADS[op], base, offset)
            put(FLOATS + rt if op in (49, 53) else rt, value)
        elif op in STORES:
            size, real = STORES[op]
            value = get(FLOATS + rt if real else rt)
            if real and value[0] == 'def' and size == 4 and rt not in state:
                value = ('def', i, FLOATS + rt)
            base, offset = (_placed(get(rs), ref), 0) if ref and ref[0] == LO16 else (get(rs), here)
            if base[0] == 'op' and base[1] == '+' and base[3][0] == 'int':
                base, offset = base[2], offset + _wide(base[3][1])
            if base[0] == 'frame':
                state['slot', base[1] + offset] = value
            self.stores[i] = ((size, real), base, offset, value)
        elif op == 0:
            self._special(i, state, get, put, rs, rt, rd, funct, word >> 6 & 31)
        elif op == 17:
            self._float(i, state, get, put, rs, rt, rd, funct, word >> 6 & 31)
        elif 24 <= op <= 27 or op in (34, 38, 55):
            put(rt, ('def', i))

    def _special(self, i, state, get, put, rs, rt, rd, funct, by):
        a, b = get(rs), get(rt)
        if funct in (33, 32, 37, 45) and 0 in (rs, rt):
            put(rd, a if rt == 0 else b)
        elif funct in (33, 32):
            put(rd, add(a, b))
        elif funct in (35, 34):
            put(rd, ('op', '-', ('int', 0), b) if rs == 0 else subtract(a, b))
        elif funct == 0:
            put(rd, _times(b, 1 << by) if by else b)
        elif funct in (2, 3):
            inner, scale = _factor(b)
            narrow = {16: 'short', 24: 'char'}.get(by)
            if narrow and scale == 1 << by:
                put(rd, ('cast', ('signed ' if narrow == 'char' else '') + narrow if funct == 3 else 'unsigned ' + narrow, inner))
            elif funct == 3 and scale > 1 and 16 <= (kept := (scale & -scale).bit_length() - 1) and by < kept and scale == 1 << kept \
                    and kept in (16, 24):  # sll 16; sra 13: a halfword scaled by 8
                put(rd, _times(('cast', 'short' if kept == 16 else 'signed char', inner), 1 << kept - by))
            else:
                put(rd, ('op', '>>', b if funct == 3 else ('cast', 'unsigned int', b), ('int', by)))
        elif funct in (4, 6, 7):
            put(rd, ('op', '<<' if funct == 4 else '>>', b if funct != 6 else ('cast', 'unsigned int', b), a))
        elif funct in (36, 37, 38):
            if b[0] != 'int' and a[0] == 'int':
                a, b = b, a
            put(rd, ('op', {36: '&', 37: '|', 38: '^'}[funct], a, b))
        elif funct == 39 and 0 in (rs, rt):
            put(rd, ('op', '^', a if rt == 0 else b, ('int', 0xffffffff)))
        elif funct in (42, 43):
            if funct == 43:
                if rs == 0:
                    put(rd, ('op', '!=', b, ('int', 0)))
                    return
                a, b = ('cast', 'unsigned int', a), ('cast', 'unsigned int', b)
            put(rd, ('op', '<', a, b))
        elif funct in (24, 25):
            state['lo'] = ('op', '*', a, b)
            state['hi'] = ('def', i)
        elif funct in (26, 27):
            state['lo'], state['hi'] = ('op', '/', a, b), ('op', '%', a, b)
        elif funct in (16, 18):
            put(rd, state.get('hi' if funct == 16 else 'lo') or ('def', i))
        elif funct not in (8, 12, 13, 15, 17, 19):
            put(rd, ('def', i))

    @staticmethod
    def _float(i, state, get, put, rs, rt, rd, funct, fd):
        if rs == 4:  # mtc1
            value = get(rt)
            put(FLOATS + rd, ('float', value[1]) if value[0] == 'int' else value)
        elif rs in (0, 2):
            value = get(FLOATS + rd)
            put(rt, ('int', value[1]) if value[0] == 'float' else value)
        elif rs in (16, 17):
            a, b = get(FLOATS + rd), get(FLOATS + rt)
            if funct < 4:
                put(FLOATS + fd, ('op', '+-*/'[funct], a, b))
            elif funct == 6:
                put(FLOATS + fd, a)
            elif funct == 7:
                put(FLOATS + fd, ('op', '-', None, a))
            elif funct in (13, 36):
                put(FLOATS + fd, ('cast', 'int', a))
            elif funct in (32, 33):
                put(FLOATS + fd, ('cast', 'float' if funct == 32 else 'double', a))
            elif funct >= 48:
                state['fcc'] = ('op', {2: '==', 4: '<', 6: '<=', 12: '<', 14: '<='}.get(funct & 15, '=='), a, b)
            else:
                put(FLOATS + fd, ('def', i))
        elif rs in (20, 21) and funct in (32, 33):
            value = get(FLOATS + rd)  # (an integer's bits, moved or loaded there)
            value = ('int', value[1]) if value[0] == 'float' else ('load', (4, True, False), *value[2:]) if value[0] == 'load' else value
            put(FLOATS + fd, ('cast', 'float' if funct == 32 else 'double', value))


def negated(condition):
    if condition[0] == 'op' and condition[1] in OPPOSITE:
        return ('op', OPPOSITE[condition[1]], *condition[2:])
    return ('op', '==', condition, ('int', 0))


OPPOSITE = {'==': '!=', '!=': '==', '<': '>=', '>=': '<', '>': '<=', '<=': '>'}
