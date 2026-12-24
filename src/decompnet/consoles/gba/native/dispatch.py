"""What a game's interrupt handler does with each interrupt, read from its instructions (consoles/gba/native).

A GBA game's interrupt handler is ARM code in the start-up code (assembly), which the native port neither runs nor has C for.
What it does is small and the same every time: look at IE and IF, pick the most urgent interrupt, acknowledge it, perhaps note it
for the BIOS, and call the C function a table holds for it. `analyse` works that out for each of the fourteen interrupts by
following the handler's instructions with only that one pending, and the order by two at a time; the port's own dispatcher
(runtime.c) then does the same, calling the game's functions through the same table. Nothing of the handler's code is run or
copied into the program. A handler this can't follow is left to the stop that names it.
"""
from __future__ import annotations

from dataclasses import dataclass

import capstone
from capstone import arm as A

ROM, ROM_END = 0x08000000, 0x0E000000
SOURCES = 14  # IF's bits
IE, IF, IME, FLAGS = 0x04000200, 0x04000202, 0x04000208, 0x03007FF8
STEPS = 400  # instructions followed: a handler that loops (a pulled cartridge's) calls nothing


class Unreadable(ValueError):
    """An instruction, or a value it depends on, this doesn't follow."""


@dataclass
class Value:
    """A register: a number (None: not known), and the address it was read from when it was loaded."""
    n: int | None = None
    at: int | None = None


@dataclass
class Effect:
    """What the handler does with what is pending: the bits it acknowledges, what it notes for IntrWait, and where the pointer
    it calls is kept (None: it calls nothing)."""
    ack: int = 0
    note: int = 0
    slot: int | None = None


@dataclass
class Table:
    address: int  # the handler's, in the ROM
    size: int
    slots: list[int]  # per source: where its C function's pointer is, 0: nothing is called
    notes: list[int]  # per source: what it sets at 0x03007FF8
    order: list[int]  # the sources, most urgent first
    clears_all: bool  # it acknowledges everything pending, not only what it handles


_MEMORY_MIRROR = {0x03FFFFF8: FLAGS, 0x03FFFFFC: 0x03007FFC}


def _shifted(kind: str, n: int, by: int) -> int:
    if kind == "lsl":
        n <<= by
    elif kind == "lsr":
        n >>= by
    elif kind == "asr":
        n = (n - (1 << 32) if n >> 31 else n) >> by
    else:  # ror
        n = n >> (by % 32) | n << (32 - by % 32)
    return n & 0xFFFFFFFF


_SHIFTS = {A.ARM_SFT_LSL: "lsl", A.ARM_SFT_LSR: "lsr", A.ARM_SFT_ASR: "asr", A.ARM_SFT_ROR: "ror"}
_SHIFTS_BY_REGISTER = {A.ARM_SFT_LSL_REG: A.ARM_SFT_LSL, A.ARM_SFT_LSR_REG: A.ARM_SFT_LSR, A.ARM_SFT_ASR_REG: A.ARM_SFT_ASR,
                       A.ARM_SFT_ROR_REG: A.ARM_SFT_ROR}


def _follow(image: bytes, start: int, pending: int) -> tuple[Effect, int]:
    """The handler's effect with `pending` (IE and IF) and how far it reached."""
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.detail = True
    regs: dict[int, Value] = {}
    stack: list[Value] = []
    effect, zero, sign, carry, overflow = Effect(), False, False, False, False
    pc, furthest = start, start

    def read(reg) -> Value:
        if reg == A.ARM_REG_PC:
            return Value(pc + 8)
        return regs.get(reg, Value())

    def operand(op) -> Value:
        if op.type == A.ARM_OP_IMM:
            return Value(op.imm & 0xFFFFFFFF)
        if op.type != A.ARM_OP_REG:
            raise Unreadable("an operand")
        value = read(op.reg)
        kind, by = op.shift.type, op.shift.value
        if not kind:
            return value
        if kind in _SHIFTS_BY_REGISTER:
            by, kind = read(by).n, _SHIFTS_BY_REGISTER[kind]
        if kind not in _SHIFTS:
            raise Unreadable("a shift")
        return Value() if value.n is None or by is None else Value(_shifted(_SHIFTS[kind], value.n, by))

    def address(mem) -> int:
        base = read(mem.base).n
        index = read(mem.index).n if mem.index else 0
        if base is None or index is None:
            raise Unreadable("an address it works out from something unknown")
        if mem.base == A.ARM_REG_PC:
            base &= ~3
        at = base + index * (mem.scale or 1) * (1 if mem.lshift == 0 else 1 << mem.lshift) + mem.disp
        return _MEMORY_MIRROR.get(at & 0xFFFFFFFF, at & 0xFFFFFFFF)

    def load(at: int, width: int) -> Value:
        io = {IE: pending, IF: pending, IME: 1}
        if at == IE and width == 4:
            return Value(pending | pending << 16)
        if at in io:
            return Value(io[at])
        if at == FLAGS:
            return Value(0, at)
        if ROM <= at < ROM + len(image):
            return Value(int.from_bytes(image[at - ROM:at - ROM + width], "little"), at)
        return Value(None, at)

    def store(at: int, value: Value, width: int) -> None:
        for offset in range(0, width, 2):
            half = None if value.n is None else value.n >> 8 * offset & 0xFFFF
            if at + offset == IF:
                if half is None:
                    raise Unreadable("what it acknowledges")
                effect.ack |= half
            elif at + offset == FLAGS:
                if half is None:
                    raise Unreadable("what it notes for the BIOS")
                effect.note |= half

    for _ in range(STEPS):
        if not ROM <= pc < ROM + len(image) - 3:
            raise Unreadable("it leaves the ROM")
        ins = next(md.disasm(image[pc - ROM:pc - ROM + 4], pc, 1), None)
        if ins is None:
            raise Unreadable("bytes that are no instruction")
        furthest = max(furthest, pc + 4)
        holds = {A.ARM_CC_EQ: zero, A.ARM_CC_NE: not zero, A.ARM_CC_HS: carry, A.ARM_CC_LO: not carry, A.ARM_CC_MI: sign,
                 A.ARM_CC_PL: not sign, A.ARM_CC_HI: carry and not zero, A.ARM_CC_LS: not carry or zero,
                 A.ARM_CC_GE: sign == overflow, A.ARM_CC_LT: sign != overflow, A.ARM_CC_GT: not zero and sign == overflow,
                 A.ARM_CC_LE: zero or sign != overflow}.get(ins.cc, True)
        if not holds:
            pc += 4
            continue
        name, ops = ins.insn_name(), ins.operands
        if name in ("b", "bl"):
            if name == "bl":
                raise Unreadable("it calls a routine of its own")
            pc = ops[0].imm & 0xFFFFFFFF
            continue
        if name == "bx" or (name == "mov" and ops[0].reg == A.ARM_REG_PC):
            to = operand(ops[0] if name == "bx" else ops[1])
            if (name == "bx" and ops[0].reg == A.ARM_REG_LR) and to.at is None:
                return effect, furthest  # it returns
            if to.at is None:
                raise Unreadable("it jumps to an address that isn't kept in a table")
            effect.slot = to.at
            return effect, furthest
        flags = ins.update_flags
        if name in ("mov", "mvn", "movs", "mvns", "lsl", "lsr", "asr", "ror"):
            value = operand(ops[1])
            if name in ("lsl", "lsr", "asr", "ror"):
                by = operand(ops[2]).n
                value = Value() if value.n is None or by is None else Value(_shifted(name, value.n, by))
            if name.startswith("mvn") and value.n is not None:
                value = Value(~value.n & 0xFFFFFFFF)
            regs[ops[0].reg] = value
            if flags:
                if value.n is None:
                    raise Unreadable("a choice on something unknown")
                zero, sign = value.n == 0, bool(value.n >> 31)
        elif name in ("add", "sub", "rsb", "and", "orr", "eor", "bic", "tst", "teq", "cmp", "cmn"):
            compare = name in ("tst", "teq", "cmp", "cmn")
            first, second = (operand(ops[0]), operand(ops[1])) if compare else (
                (operand(ops[1]), operand(ops[2])) if len(ops) > 2 else (operand(ops[0]), operand(ops[1])))
            x, y = first.n, second.n
            if x is None or y is None:
                if compare or flags:
                    raise Unreadable("a choice on something unknown")
                regs[ops[0].reg] = Value()
            else:
                if name in ("add", "cmn"):
                    wide = x + y
                    n, c = wide & 0xFFFFFFFF, wide >> 32 != 0
                    v = bool(~(x ^ y) & (x ^ n) & 0x80000000)
                elif name in ("sub", "cmp", "rsb"):
                    if name == "rsb":
                        x, y = y, x
                    n, c = (x - y) & 0xFFFFFFFF, x >= y
                    v = bool((x ^ y) & (x ^ n) & 0x80000000)
                else:
                    n = {"and": x & y, "tst": x & y, "orr": x | y, "eor": x ^ y, "teq": x ^ y, "bic": x & ~y & 0xFFFFFFFF}[name]
                    c, v = carry, overflow
                if not compare:
                    regs[ops[0].reg] = Value(n)
                if compare or flags:
                    zero, sign, carry, overflow = n == 0, bool(n >> 31), c, v
        elif name.startswith(("ldr", "str")):
            width = 1 if name.startswith(("ldrb", "strb", "ldrsb")) else 2 if name.startswith(("ldrh", "strh", "ldrsh")) else 4
            mem = ops[1].mem
            after = len(ops) > 2  # [base], #n
            at = address(mem) if not after else address(mem)
            if name.startswith("ldr"):
                regs[ops[0].reg] = load(at, width)
            else:
                store(at, read(ops[0].reg), width)
            if ins.writeback and mem.base != A.ARM_REG_SP:
                raise Unreadable("an address it moves as it goes")
        elif name in ("push", "stmdb", "stmfd") or (name == "stm"):
            listed = ops if name == "push" else ops[1:]
            stack += [read(o.reg) for o in reversed(listed)]
        elif name in ("pop", "ldm", "ldmia", "ldmfd"):
            for o in (ops if name == "pop" else ops[1:]):
                regs[o.reg] = stack.pop() if stack else Value()
        elif name == "mrs":
            regs[ops[0].reg] = Value()
        elif name != "msr" and name != "nop":
            raise Unreadable(f"the instruction {name}")
        pc += 4
    return effect, furthest  # it goes round for ever: nothing is called


def analyse(image: bytes, address: int) -> Table | None:
    """What the ARM handler at `address` in the ROM does (None: it can't be followed, or it calls nothing)."""
    slots, notes, end, clears_all = [], [], address, False
    try:
        for source in range(SOURCES):
            effect, furthest = _follow(image, address, 1 << source)
            end = max(end, furthest)
            slots.append(effect.slot or 0)
            notes.append(effect.note)
        # the order: with two pending, whose function is called is the more urgent one's
        wins = [0] * SOURCES
        for a in range(SOURCES):
            for b in range(a + 1, SOURCES):
                if slots[a] == slots[b]:
                    continue
                effect, _ = _follow(image, address, 1 << a | 1 << b)
                if effect.slot == slots[a]:
                    wins[a] += 1
                elif effect.slot == slots[b]:
                    wins[b] += 1
                if effect.ack == 1 << a | 1 << b:
                    clears_all = True
    except Unreadable:
        return None
    if not any(slots):
        return None
    order = sorted(range(SOURCES), key=lambda s: (-wins[s], s))
    return Table(address, end - address, slots, notes, order, clears_all)
