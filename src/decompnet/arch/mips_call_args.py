"""Which argument registers and stack words a MIPS O32 function sets before each of its calls.

`passed` reads a target's code for the arguments it certainly passes, `unread` a candidate's for what it sets up the same
way, so that code identical to the target's never passes fewer than it. A value set for a call and read by nothing
before it can only be an argument: a compiler keeps nothing in an argument register or an outgoing stack word across a
call. One that is also read on the way (a temporary, an address) may or may not be, so it proves nothing.

Floating-point arguments are not read: a function that passes them leaves the integer registers they stand for unset,
which only ever makes `passed` count fewer.
"""
from __future__ import annotations

REGISTERS = (4, 5, 6, 7)                    # $a0-$a3
STACK = tuple(range(0x10, 0x40, 4))         # the outgoing words of the fifth argument on
_SLOTS = len(REGISTERS) + len(STACK)
_ENTRY, _CLOBBERED, _UNREAD, _READ = 1, 2, 4, 8
_SET = _UNREAD | _READ
_SAVED = {16, 17, 18, 19, 20, 21, 22, 23, 28, 30, 31}
_STORES = {40: 4, 41: 4, 42: 4, 43: 4, 44: 4, 45: 4, 46: 4, 56: 4, 57: 4, 61: 8, 63: 8}   # opcode: bytes
_FLOAT_STORES = {57, 61}
_SP = 29
_JUMPS = 20_000                             # rounds of the walk before it gives up


def _signed(word):
    return (word & 0xFFFF) - ((word & 0x8000) << 1)


class _Instruction:
    __slots__ = ('reads', 'write', 'store', 'load', 'kind', 'target', 'likely', 'address_of')

    def __init__(self, word: int, index: int):
        op, rs, rt, rd, funct = word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31, word & 63
        self.reads, self.write, self.store, self.load, self.address_of = (), None, None, None, None
        self.kind, self.target, self.likely = '', None, False
        if op == 0:
            if funct in (8, 9):
                self.reads, self.kind = (rs,), 'jalr' if funct == 9 else 'return' if rs == 31 else 'table'
            elif funct in (16, 18):                                             # mfhi, mflo
                self.write = rd
            elif funct in (17, 19):                                             # mthi, mtlo
                self.reads = (rs,)
            elif 24 <= funct <= 31:                                             # mult, div
                self.reads = (rs, rt)
            elif funct in (0, 2, 3, 56, 58, 59, 60, 62, 63):                    # shifts by a constant
                self.reads, self.write = (rt,), rd
            elif funct not in (12, 13, 15):
                self.reads, self.write = (rs, rt), rd
        elif op == 1:
            self.reads, self.kind, self.likely = (rs,), 'branch', rt in (2, 3, 18, 19)
        elif op in (2, 3):
            self.kind = 'jal' if op == 3 else 'j'
        elif op in (4, 5, 20, 21):
            self.reads, self.kind, self.likely = (rs, rt), 'branch', op >= 20
            if op in (4, 20) and rs == rt == 0:
                self.kind = 'always'
        elif op in (6, 7, 22, 23):
            self.reads, self.kind, self.likely = (rs,), 'branch', op >= 20
        elif op in (16, 17, 18, 19):
            if rs == 8:
                self.kind, self.likely = 'branch', bool(rt & 2)
            elif rs in (0, 1, 2):                                               # mfc, dmfc, cfc
                self.write = rt
            elif rs in (4, 5, 6):                                               # mtc, dmtc, ctc
                self.reads = (rt,)
        elif op in _STORES:
            self.reads = (rs,) if op in _FLOAT_STORES else (rs, rt)
            if rs == _SP:
                self.store = (_signed(word), _STORES[op], None if op in _FLOAT_STORES else rt)
        elif op in (49, 53):                                                    # lwc1, ldc1
            self.reads = (rs,)
        elif op != 47:                                                          # (cache)
            self.reads = (rs, rt) if op in (26, 27, 34, 38) else (rs,)
            self.write = rt
            if op >= 32 and rs == _SP:
                self.load = _signed(word)
            elif op in (8, 9, 24, 25) and rs == _SP and rt != _SP:
                self.address_of = _signed(word)
        if self.kind in ('branch', 'always'):
            self.target = index + 1 + _signed(word)
        if self.write == 0:
            self.write = None


def _walk(words, jumps):
    """{index of each call: the state of every slot when it is made}, or None for code whose flow can't be followed.
    `jumps`: {index of a `j` within the function: the index it goes to}."""
    code = [_Instruction(w, i) for i, w in enumerate(words)]
    saves, written = set(), set()
    for i, c in enumerate(code):            # (a register saved before anything sets it is not an argument)
        if c.store and c.store[2] in _SAVED and c.store[2] not in written:
            saves.add(i)
        if c.write is not None:
            written.add(c.write)
    n = len(code)
    seen: list = [None] * n
    calls: dict = {}
    work: list = []

    def merge(index, state):
        if not 0 <= index < n:
            return
        old = seen[index]
        new = state if old is None else tuple(a | b for a, b in zip(old, state))
        if new != old:
            seen[index] = new
            work.append(index)

    def step(index, state):
        if not 0 <= index < n:
            return state
        c, state = code[index], list(state)
        for k, register in enumerate(REGISTERS):
            if register in c.reads and state[k] & _UNREAD:
                state[k] = state[k] & ~_UNREAD | _READ
        if c.load in STACK:
            k = 4 + STACK.index(c.load)
            if state[k] & _UNREAD:
                state[k] = state[k] & ~_UNREAD | _READ
        if c.write in REGISTERS:
            state[REGISTERS.index(c.write)] = _UNREAD
        if c.store and index not in saves:
            offset, width, _ = c.store
            for o in range(offset, offset + width, 4):
                if o in STACK:
                    state[4 + STACK.index(o)] = _UNREAD
        return tuple(state)

    clobbered = (_CLOBBERED,) * _SLOTS
    merge(0, (_ENTRY,) * _SLOTS)
    tables: tuple = ()
    for _ in range(_JUMPS):
        if not work:
            missed = [i for i in range(1, n) if seen[i] is None and words[i] and not code[i - 1].kind]
            if not tables or not missed:
                return calls, code
            merge(missed[0], tables)        # (a jump table's case: nothing else leads to it)
            continue
        i = work.pop()
        state, c = seen[i], code[i]
        if c.kind in ('jal', 'jalr'):
            calls[i] = step(i + 1, step(i, state))
            merge(i + 2, clobbered)
        elif c.kind == 'j':
            after = step(i + 1, state)
            if i in jumps:
                merge(jumps[i], after)
            else:
                calls[i] = after            # (a tail call)
        elif c.kind == 'return':
            step(i + 1, state)
        elif c.kind == 'table':
            after = step(i + 1, step(i, state))
            tables = tuple(a | b for a, b in zip(tables, after)) if tables else after
        elif c.kind == 'always':
            merge(c.target, step(i + 1, state))
        elif c.kind == 'branch':
            tested = step(i, state)
            if c.likely:
                merge(c.target, step(i + 1, tested))
                merge(i + 2, tested)
            else:
                after = step(i + 1, tested)
                merge(c.target, after)
                merge(i + 2, after)
        else:
            merge(i + 1, step(i, state))
    return None


def _each(words, jumps, callees, count):
    """{callee: the arguments `count` finds at each of its calls, fewest first}."""
    walked = _walk(words, jumps)
    if walked is None:
        return None
    calls, code = walked
    out: dict = {}
    for i, state in calls.items():
        callee = callees.get(i)
        if callee is not None:
            out.setdefault(callee, []).append(count(state, code))
    for counts in out.values():
        counts.sort()
    return out


def _reached(state):
    """(place, its state) for each place that may hold an argument. A register the code sets shows the ones before it
    are passed too, whatever they look like (the caller's own handed on untouched), unless one was lost to an earlier
    call; a stack word counts only after all four registers and every word before it (a local's store looks the same)."""
    for k in range(_SLOTS):
        if k >= len(REGISTERS) and (not state[k - 1] & _SET or state[k] & ~_SET or not state[k]):
            return
        if state[k] & _CLOBBERED:
            return
        yield k, state[k]


def _certain(state, code):
    addresses = [c.address_of for c in code if c.address_of is not None]
    count = 0
    for k, value in _reached(state):
        # (past the registers, a word at or above a local whose address is taken may be that local)
        local = k >= 4 and any(a <= STACK[k - 4] for a in addresses)
        if value == _UNREAD and not local:
            count = k + 1
    return count


def _unread(state, code):
    return max((k + 1 for k, value in _reached(state) if value == _UNREAD), default=0)


def passed(words, jumps, callees):
    """{callee: how many arguments the code certainly passes it at each call, fewest first}. `callees`: {index of a
    call: whom it calls}."""
    return _each(words, jumps, callees, _certain)


def unread(words, jumps, callees):
    """{callee: how many arguments the code sets up and reads nothing of before each call, fewest first}: `passed`
    without its doubt about locals, asked of a candidate, whose own temporaries in argument registers must not count."""
    return _each(words, jumps, callees, _unread)
