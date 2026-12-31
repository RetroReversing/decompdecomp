"""A small MIPS II interpreter: what a function's code does that can be seen from outside it.

A lower score is not a better program: autopilot's fits saved C as a function's best that stored another variable, took a
look-alike's constants or dropped a call, and scored closer for it (app/wrong_program.py). Running the target and the
compiled C on the same made-up inputs tells those apart where no reading of the two listings does: the calls with their
arguments, the writes outside the stack between them, and the result.

Nothing real is emulated. Memory that nobody wrote holds values that depend only on the seed and the address (small
numbers, pointers into one arena, floats), a call changes all of it and returns such a value, and the stack is the
function's own. So two bodies that do the same see the same, however they use their registers and frame.

Bounded and deterministic: at most STEPS instructions and CALLS calls a run, and an instruction it can't follow (64-bit,
coprocessor 2, a jump nowhere) raises `Unsupported`, which is no verdict, never a pass or a failure.
"""
from __future__ import annotations

import functools
import math
import struct
import zlib
from dataclasses import dataclass, field

STEPS = 6000
CALLS = 40
M32 = 0xffffffff
STACK = 0x7fff0000
RET = 0xdead0000
ARENA = 0x80200000
DATA = 0x90000000  # where a compiled object's own data goes, out of the game's way
_STACK_WORD = 0x5AC5AC50  # a stack address written outside the stack: which one depends on the frame's layout
_CLOBBERED = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 24, 25)


class Unsupported(Exception):
    """This code can't be run here."""


@dataclass
class Program:
    words: list
    base: int
    big: bool = True
    calls: dict = field(default_factory=dict)  # instruction index -> the callee's address (a relocated jal or j)
    data: dict = field(default_factory=dict)   # byte address -> byte, a compiled object's own data
    gp: int = 0


@dataclass
class Trace:
    events: list
    final: tuple | None  # (writes, v0, f0, f1); None when the run didn't end
    steps: int = 0


def _signed(value, bits=16):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


def _s32(value):
    return value - 0x100000000 if value & 0x80000000 else value


def rnd(*parts) -> int:
    return zlib.crc32(repr(parts).encode())


def value(h: int) -> int:
    """A word of memory or an argument: often a small number, often a pointer into an arena, sometimes anything
    (but no address in KSEG1: only an address the code itself spells out is a device's)."""
    kind, rest = h % 20, h >> 5
    if kind < 6:
        return rest % 4
    if kind < 8:
        return (rest % 12) - 3 & M32
    if kind < 9:
        return rest % 0x300
    if kind < 15:
        return ARENA + (rest % 16) * 0x200
    if kind < 16:
        return (0x3f800000, 0x40000000, 0xbf800000, 0x42c80000)[rest % 4]
    if kind < 17:
        return rest % 3 * 0x80808080 & M32
    return (h * 2654435761) & 0xdfffffff


@functools.lru_cache(maxsize=1 << 15)
def _unwritten(seed: int, index: int, epoch: int) -> int:
    """The word of memory nobody wrote (kept: the target and both sources read the same ones)."""
    return value(rnd(seed, index, epoch))


def _bits(x: float) -> int:
    if x != x:
        return 0x7fbfffff  # (the processor's own NaN: which operand's payload Python keeps depends on their order)
    try:
        return struct.unpack('>I', struct.pack('>f', x))[0]
    except (OverflowError, ValueError):
        return 0x7f800000 if x > 0 else 0xff800000


def _float(word: int) -> float:
    return struct.unpack('>f', struct.pack('>I', word & M32))[0]


def run(program: Program, seed: int, arity, *, rom=None, devices=(), fixed=(),
        limit: int = STEPS) -> Trace:
    """One call of `program` on the inputs of `seed`. `arity(callee)`: how many arguments that call passes.
    `rom(address, size) -> bytes | None` answers float constants and the function's own jump tables. `devices`: the
    (first, past the end) addresses of the console's device registers, where the order of accesses is what the code does
    (a compiler may swap two plain accesses to RAM).
    `fixed`: {byte address: byte} of the game's constants, whatever width reads them."""
    words, calls, base, big, gp = program.words, program.calls, program.base, program.big, program.gp
    end = base + 4 * len(words)
    R, F = [0] * 32, [0] * 32
    hi = lo = fcc = 0
    static = dict(program.data)
    over: dict = {}
    stack: dict = {}
    epoch = count = 0
    events: list = []
    own_a0 = False  # (whether the code set $a0 up since the last call)
    written = {4, 5, 6, 7}
    R[28], R[29], R[31] = gp, STACK, RET
    for i in range(4):
        R[4 + i] = value(rnd(seed, 'a', i))
    for r in (12, 13, 14, 15):
        F[r] = _bits((rnd(seed, 'f', r & ~1) % 9) - 3.0)
    for r in (16, 17, 18, 19, 20, 21, 22, 23, 30):
        R[r] = rnd('poison', r)
    for r in range(20, 32):
        F[r] = rnd('fpoison', r)
    for off in range(16, 80, 4):
        word = value(rnd(seed, 'sa', off))
        for j, byte in enumerate(word.to_bytes(4, 'big' if big else 'little')):
            stack[STACK + off + j] = byte

    def in_stack(a):
        return STACK - 0x8000 <= a < STACK + 0x100

    blank = {4: 0, 5: M32}.get(seed % 6)  # (some inputs: memory all one value, so a search loop runs to its end)

    def device(a):
        return any(first <= a < past for first, past in devices)

    def load(a, n):
        a &= M32
        got = bytearray(n)
        for j in range(n):
            b = (a + j) & M32
            if in_stack(b):
                got[j] = stack.get(b, 0)
            elif b in over:
                got[j] = over[b]
            elif b in static:
                got[j] = static[b]
            elif b in fixed:
                got[j] = fixed[b]
            else:  # (bytes of one word agree, whichever width reads them)
                word = _unwritten(seed, b >> 2, epoch) if blank is None else blank
                got[j] = word >> 8 * (3 - (b & 3) if big else b & 3) & 255
        if devices and device(a):
            events.append(('load', a, n))
        return int.from_bytes(got, 'big' if big else 'little')

    def constant(a, n):
        """`n` bytes the game holds at `a`, when nothing here wrote there."""
        if rom is None or any((a + j) in over or (a + j) in static or in_stack(a + j) for j in range(n)):
            return None
        got = rom(a, n)
        return None if got is None or len(got) != n else int.from_bytes(bytes(got), 'big' if big else 'little')

    def store(a, n, v):
        a &= M32
        v &= (1 << 8 * n) - 1
        outside = not in_stack(a)
        if outside and n == 4 and in_stack(v):
            v = _STACK_WORD
        for j, byte in enumerate(v.to_bytes(n, 'big' if big else 'little')):
            (over if outside else stack)[(a + j) & M32] = byte
        if devices and device(a):
            events.append(('store', a, n, v))

    def double(i):
        return struct.unpack('>d', struct.pack('>II', F[i | 1], F[i & ~1]))[0]

    def set_double(i, x):
        F[i | 1], F[i & ~1] = struct.unpack('>II', struct.pack('>d', x)) if x == x else (0x7ff7ffff, 0xffffffff)

    def seen(v):
        return 'SP' if in_stack(v) else v

    pc = program.base
    npc = pc + 4
    steps = 0
    pending = None
    while pc != RET:
        steps += 1
        if steps > limit:
            return Trace(events, None, steps)
        if not base <= pc < end:
            raise Unsupported('ran outside the function')
        i = (pc - base) >> 2
        w = words[i]
        op, rs, rt = w >> 26, w >> 21 & 31, w >> 16 & 31
        rd, sa, fn = w >> 11 & 31, w >> 6 & 31, w & 63
        imm = w & 0xffff
        simm = _signed(imm)
        nxt = npc + 4
        skip = False
        call = None
        branch = None  # (taken, likely)
        target = None  # the register or FPU register written
        if op == 0:
            a, b = R[rs], R[rt]
            v = None
            if fn == 0:
                v = b << sa
            elif fn == 2:
                v = b >> sa
            elif fn == 3:
                v = _s32(b) >> sa
            elif fn == 4:
                v = b << (a & 31)
            elif fn == 6:
                v = b >> (a & 31)
            elif fn == 7:
                v = _s32(b) >> (a & 31)
            elif fn == 8:
                if a != RET and not base <= a < end:
                    raise Unsupported('jumps to another function through a register')
                nxt = a
            elif fn == 9:
                call = ('pointer', a)
                R[31] = pc + 8
            elif fn == 16:
                v = hi
            elif fn == 18:
                v = lo
            elif fn == 17:
                hi = a
            elif fn == 19:
                lo = a
            elif fn == 24:
                p = _s32(a) * _s32(b)
                lo, hi = p & M32, p >> 32 & M32
            elif fn == 25:
                p = a * b
                lo, hi = p & M32, p >> 32 & M32
            elif fn == 26:
                if b:
                    q = abs(_s32(a)) // abs(_s32(b))
                    if (_s32(a) < 0) != (_s32(b) < 0):
                        q = -q
                    lo, hi = q & M32, (_s32(a) - q * _s32(b)) & M32
                else:
                    lo = hi = 0
            elif fn == 27:
                lo, hi = (a // b, a % b) if b else (0, 0)
            elif fn == 45 and not (rs and rt):
                v = a | b  # (daddu with $zero: the move -mips3 compilers write; other 64-bit arithmetic isn't run)
            elif fn in (32, 33):
                v = a + b
            elif fn in (34, 35):
                v = a - b
            elif fn == 36:
                v = a & b
            elif fn == 37:
                v = a | b
            elif fn == 38:
                v = a ^ b
            elif fn == 39:
                v = ~(a | b)
            elif fn == 42:
                v = int(_s32(a) < _s32(b))
            elif fn == 43:
                v = int(a < b)
            elif fn not in (13, 15, 52):  # (break and trap guard a division; sync)
                raise Unsupported(f'instruction {w:08x}')
            if v is not None:
                R[rd] = v & M32
                target = rd
        elif op == 1:
            v = _s32(R[rs])
            if rt not in (0, 1, 2, 3):
                raise Unsupported(f'instruction {w:08x}')
            branch = (v < 0 if rt in (0, 2) else v >= 0), rt >= 2
        elif op in (2, 3):
            to = (pc & 0xf0000000) | (w & 0x3ffffff) << 2
            to = calls.get(i, to)
            if op == 3:
                R[31] = pc + 8
                call = ('call', to)
            elif base <= to < end:
                nxt = to
            else:  # a tail call: its delay slot, the callee, then back to our caller
                call = ('call', to)
                nxt = R[31]
        elif op in (4, 20):
            branch = R[rs] == R[rt], op == 20
        elif op in (5, 21):
            branch = R[rs] != R[rt], op == 21
        elif op in (6, 22):
            branch = _s32(R[rs]) <= 0, op == 22
        elif op in (7, 23):
            branch = _s32(R[rs]) > 0, op == 23
        elif 8 <= op <= 15:
            a = R[rs]
            R[rt] = ((a + simm) if op in (8, 9) else int(_s32(a) < simm) if op == 10 else int(a < (simm & M32)) if op == 11
                     else a & imm if op == 12 else a | imm if op == 13 else a ^ imm if op == 14 else imm << 16) & M32
            target = rt
        elif op in (32, 33, 35, 36, 37):
            a = (R[rs] + simm) & M32
            size = {32: 1, 36: 1, 33: 2, 37: 2, 35: 4}[op]
            held = constant(a, 4) if op == 35 else None
            v = held if held is not None and base <= held < end else load(a, size)  # (its own jump table)
            R[rt] = (_signed(v, 8 * size) if op in (32, 33) else v) & M32
            target = rt
        elif op in (40, 41, 43):
            store(R[rs] + simm, {40: 1, 41: 2, 43: 4}[op], R[rt])
        elif op in (34, 38):  # lwl, lwr
            a = (R[rs] + simm) & M32
            k = a & 3
            if (op == 34) == big:  # the bytes from `a` to the word's end
                n = 4 - k
                v = load(a, n)
            else:  # the bytes from the word's start to `a`
                n = k + 1
                v = load(a - k, n)
            if op == 34:
                R[rt] = (v << 8 * (4 - n) | R[rt] & ((1 << 8 * (4 - n)) - 1)) & M32
            else:
                R[rt] = (R[rt] & ~((1 << 8 * n) - 1) | v) & M32
            target = rt
        elif op in (42, 46):  # swl, swr
            a = (R[rs] + simm) & M32
            k = a & 3
            from_a = (op == 42) == big
            n, at = (4 - k, a) if from_a else (k + 1, a - k)
            store(at, n, R[rt] >> 8 * (4 - n) if op == 42 else R[rt])
        elif op in (49, 53):  # lwc1, ldc1
            a = (R[rs] + simm) & M32
            size = 4 if op == 49 else 8
            held = constant(a, size)
            if op == 49:
                F[rt] = load(a, 4) if held is None else held
            elif held is None:
                first, second = load(a, 4), load(a + 4, 4)
                F[rt & ~1], F[rt | 1] = (second, first) if big else (first, second)
            else:
                F[rt & ~1], F[rt | 1] = held & M32, held >> 32
            written.add(32 + rt)
        elif op in (57, 61):  # swc1, sdc1
            if op == 57:
                store(R[rs] + simm, 4, F[rt])
            else:
                first, second = (F[rt | 1], F[rt & ~1]) if big else (F[rt & ~1], F[rt | 1])
                store(R[rs] + simm, 4, first)
                store(R[rs] + simm + 4, 4, second)
        elif op == 17:
            fmt, ft, fs, fd = rs, rt, rd, sa
            if fmt == 0:
                R[rt] = F[fs]
                written.add(rt)
                own_a0 = own_a0 or rt == 4
            elif fmt == 4:
                F[fs] = R[rt]
                written.add(32 + fs)
            elif fmt == 2:
                R[rt] = 0
            elif fmt == 6:
                pass
            elif fmt == 8:
                branch = fcc == (rt & 1), bool(rt & 2)
            elif fmt in (16, 17, 20):
                if fmt == 16:
                    x, y = _float(F[fs]), _float(F[ft])
                elif fmt == 17:
                    x, y = double(fs), double(ft)
                else:
                    x, y = float(_s32(F[fs])), 0.0
                z = None
                if fmt == 20 and fn not in (32, 33):
                    raise Unsupported(f'instruction {w:08x}')
                if fn == 0:
                    z = x + y
                elif fn == 1:
                    z = x - y
                elif fn == 2:
                    z = x * y
                elif fn == 3:
                    z = x / y if y else math.copysign(math.inf, x) if x else math.nan
                elif fn == 4:
                    z = math.sqrt(x) if x >= 0 else math.nan
                elif fn == 5:
                    z = abs(x)
                elif fn == 6:  # (a move copies the bits, whatever they are)
                    F[fd] = F[fs]
                    if fmt == 17:
                        F[fd | 1], F[fd & ~1] = F[fs | 1], F[fs & ~1]
                elif fn == 7:
                    z = -x
                elif fn in (12, 13, 14, 15, 36):
                    if x != x or abs(x) >= 2 ** 31:
                        F[fd] = 0x7fffffff
                    else:
                        how = {12: round, 13: math.trunc, 14: math.ceil, 15: math.floor, 36: round}[fn]
                        F[fd] = int(how(x)) & M32
                elif fn == 32:
                    F[fd] = _bits(x)
                elif fn == 33:
                    set_double(fd, x)
                elif fn >= 48:
                    unordered = x != x or y != y
                    fcc = int(bool((fn & 1 and unordered) or (fn & 2 and x == y) or (fn & 4 and x < y)))
                else:
                    raise Unsupported(f'instruction {w:08x}')
                if z is not None:
                    if fmt == 16:
                        F[fd] = _bits(z)
                    else:
                        set_double(fd, z)
                if fn < 48:
                    written.add(32 + fd)
            else:
                raise Unsupported(f'instruction {w:08x}')
        else:
            raise Unsupported(f'instruction {w:08x}')
        if target is not None:
            written.add(target)
            own_a0 = own_a0 or target == 4
        if branch is not None:
            taken, likely = branch
            if taken:
                nxt = pc + 4 + (simm << 2)
            elif likely:
                skip = True
        R[0] = 0
        if skip:
            pc = npc + 4
            npc = pc + 4
        else:
            pc, npc = npc, nxt
        if call:
            pending = call
            continue
        if not pending:
            continue
        kind, what = pending
        pending = None
        name = what if kind == 'call' else ('pointer', seen(what))
        passed = arity(what if kind == 'call' else None)
        args = [seen(R[4 + k]) if 4 + k in written else None for k in range(min(passed, 4))]
        args += [seen(load(R[29] + 4 * k, 4)) for k in range(4, passed)]
        # a float travels in $f12 only when the first argument is one, and then nothing is put in $a0: with $a0 set up
        # (or no arguments), what is in $f12 is a value left there.
        floats = tuple(F[r] if 32 + r in written and passed and not own_a0 else None for r in (12, 14))
        own_a0 = False
        pointed = []
        for k in range(min(passed, 4)):
            a = R[4 + k]
            if 4 + k in written and in_stack(a):
                window = tuple(stack.get(a + j) for j in range(8))
                # nothing at its start: what follows is whatever local the frame happens to put there
                pointed.append(window if window[:4] != (None,) * 4 else None)
        events.append(('call', name, tuple(args), floats, tuple(pointed), tuple(sorted(over.items()))))
        count += 1
        if count > CALLS:
            return Trace(events, None, steps)
        over.clear()
        static.clear()
        epoch += 1
        for k in range(min(passed, 4)):  # what the callee writes through a pointer to our frame
            a = R[4 + k]
            if 4 + k in written and in_stack(a):
                word = value(rnd(seed, 'out', name, count, k))
                for j, byte in enumerate(word.to_bytes(4, 'big' if big else 'little')):
                    stack[a + j] = byte
        for r in _CLOBBERED:
            R[r] = rnd('clob', r)
        for r in range(20):
            F[r] = rnd('fclob', r)
        R[2] = value(rnd(seed, 'ret', str(name), count))
        R[3] = value(rnd(seed, 'ret3', str(name), count))
        F[0], F[1] = _bits((rnd(seed, 'fret', str(name), count) % 11) - 4.0), 0
        written.clear()
        pc = R[31]
        npc = pc + 4
    return Trace(events, (tuple(sorted(over.items())), R[2], F[0], F[1]), steps)


def difference(target: Trace, other: Trace, returns: str | None) -> str | None:
    """What `other` does that the target doesn't, or None. `returns`: the function's result as C declares it: None for
    void, else 'int', 'short', 'char', 'float' or 'double' (only that much of the result registers is compared)."""
    a, b = target, other
    if a.final is None or b.final is None:
        if a.final is not None and a.steps * 2 < b.steps:
            return 'does not end'
        n = max(0, min(len(a.events), len(b.events)) - 1)
        return None if a.events[:n] == b.events[:n] else 'events'
    if len(a.events) != len(b.events):
        return 'number of calls'
    for x, y in zip(a.events, b.events):
        if x == y:
            continue
        if x[0] != 'call' or y[0] != 'call':
            return 'order of volatile accesses'
        for k, what in ((1, 'callee'), (2, 'arguments'), (3, 'float arguments'), (4, 'stack buffer'), (5, 'writes')):
            if x[k] != y[k]:
                return what
    if a.final[0] != b.final[0]:
        return 'writes'
    if returns == 'float':
        same = a.final[2] == b.final[2]
    elif returns == 'double':
        same = a.final[2:] == b.final[2:]
    elif returns:
        mask = {'char': 0xff, 'short': 0xffff}.get(returns, M32)
        same = a.final[1] & mask == b.final[1] & mask
    else:
        same = True
    return None if same else 'result'


def differences(target: Trace, other: Trace, returns: str | None) -> frozenset:
    """Every place `other` does something else than the target on one input, where `difference` names the first: two
    sources as often wrong are told apart by one being wrong everywhere the other is, and elsewhere besides."""
    first = difference(target, other, returns)
    if first is None:
        return frozenset()
    a, b = target, other
    if a.final is None or b.final is None or len(a.events) != len(b.events) or first == 'order of volatile accesses':
        return frozenset({first})
    found = set()

    def written(was, now, *where):
        """Each byte of memory the two left differently."""
        was, now = dict(was), dict(now)
        found.update((*where, address) for address in was.keys() | now.keys() if was.get(address) != now.get(address))

    for n, (x, y) in enumerate(zip(a.events, b.events)):
        if x == y or x[0] != 'call':
            continue
        for k in (1, 3, 4):
            if x[k] != y[k]:
                found.add((n, k))
        for j in range(max(len(x[2]), len(y[2]))):  # (argument by argument)
            if x[2][j:j + 1] != y[2][j:j + 1]:
                found.add((n, 2, j))
        written(x[5], y[5], n)
    written(a.final[0], b.final[0])
    if difference(Trace([], ((), *a.final[1:]), 0), Trace([], ((), *b.final[1:]), 0), returns):
        found.add('result')
    return frozenset(found)
