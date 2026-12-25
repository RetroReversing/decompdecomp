"""ARM and Thumb code for the inline assembly evidence (asm_evidence.py): its instructions without the literal pools
between them, and the few forms an ARM C compiler doesn't print.

The forms came from a GBA sound library whose C matched but for them: a fixed delay between two DMA writes, a register
kept on the stack around one call, a call into RAM that makes its own return address. A flash writer added the jump into
RAM that never comes back: its `bx` is written like the one every interworking function returns with.
"""

from __future__ import annotations

import re

import capstone

from . import asm_forms
from .asm_forms import NEVER_EMITTED, Op

_ARM = capstone.arm
NO_EFFECT, SPECIAL_REGISTER, PC_CALL, SAVED_AROUND_CALL = "no_effect", "special_register", "pc_call", "saved_around_call"
REASONS = {
    NO_EFFECT: "a delay: instructions that change nothing (nop, mov r3, r3)",
    SPECIAL_REGISTER: "a register C has no way to name: the status register, a coprocessor, or pc and lr as plain values",
    PC_CALL: "a call that makes its own return address from pc (mov r2, pc ... mov lr, r2 ... bx r1), with the moves "
             "that set up its arguments",
    SAVED_AROUND_CALL: "a register pushed before one call and popped after it, in the middle of the function",
    **asm_forms.REASONS,
}


_ABS32 = 2  # R_ARM_ABS32: the only relocation whose addend is part of what it refers to


def from_object(data: bytes, name: str):
    """(one function of an ARM object file as a FunctionObj, its processor "thumb" or "arm"; the names of what else the
    object defines), or None. Thumb code's symbol is its address plus one."""
    from io import BytesIO

    from elftools.elf.elffile import ELFFile
    from elftools.elf.relocation import RelocationSection

    from ..elfobj import FunctionObj, Reloc, _function_symbols

    elf = ELFFile(BytesIO(data))
    found = _function_symbols(elf).get(name)
    if found is None:
        return None
    shndx, start, size = found
    symbols = elf.get_section_by_name(".symtab")
    modes = sorted((s["st_value"], s.name[1]) for s in symbols.iter_symbols()
                   if s.name[:2] in ("$a", "$t") and s["st_shndx"] == shndx and s["st_value"] <= start)
    thumb = bool(start & 1) or bool(modes) and modes[-1][1] == "t"
    start &= ~1
    code = elf.get_section(shndx).data()[start:start + size]
    relocs, defined = [], set()
    for section in elf.iter_sections():
        if not isinstance(section, RelocationSection) or section["sh_info"] != shndx:
            continue
        for rel in section.iter_relocations():
            at = rel["r_offset"] - start
            if not 0 <= at < len(code) or rel["r_info_type"] == 40:  # (V4BX marks a bx)
                continue
            symbol = symbols.get_symbol(rel["r_info_sym"])
            into = int.from_bytes(code[at:at + 4], "little") if rel["r_info_type"] == _ABS32 else 0
            who, section_symbol = symbol.name, symbol["st_info"]["type"] == "STT_SECTION"
            if symbol["st_shndx"] == shndx and start <= (value := (0 if section_symbol else symbol["st_value"] & ~1) + into) \
                    < start + size and (section_symbol or rel["r_info_type"] == _ABS32):
                who, into = name, value - start
            elif section_symbol:
                who = elf.get_section(symbol["st_shndx"]).name
            if who != name and symbol["st_shndx"] != "SHN_UNDEF":
                defined.add(who)
            relocs.append(Reloc(at, rel["r_info_type"], who, into))
    return FunctionObj(name, "thumb" if thumb else "arm", False, code, relocs), defined


def _decoder(thumb: bool):
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB if thumb else capstone.CS_MODE_ARM)
    md.detail = True
    return md


def read(code: bytes, thumb: bool, names: dict[int, tuple[str, int]], own: str, base: int | None = None) -> list[Op]:
    """The function's instructions. `names`: {offset: (what a relocated word or call refers to, how far into it)}.
    `base`: where the code is linked, for one that already is (its words are the addresses themselves)."""
    md, size = _decoder(thumb), len(code)
    pool: dict[int, int] = {}  # {offset: bytes}: what is data
    tables: dict[int, tuple[int, ...]] = {}

    def word(at: int) -> int:
        return int.from_bytes(code[at:at + 4], "little")

    def inside(at: int) -> int | None:
        """Where in this function the word at `at` points, or None."""
        if at in names:
            name, off = names[at]
            return off & ~1 if name == own and 0 <= off < size else None
        value = word(at)
        return (value & ~1) - base if base is not None and base <= value < base + size else None

    def value_of(at: int) -> str:
        if at in names:
            name, off = names[at]
            return f"={name}{off:+#x}" if off else f"={name}"
        return f"={word(at):#x}"

    out: list[Op] = []
    at, step = 0, 2 if thumb else 4
    while at + step <= size:
        if at in pool:
            at += pool[at]
            continue
        ins = next(md.disasm(code[at:at + 4], at, 1), None)
        if ins is None:
            out.append(Op(at, step, ".word", code[at:at + step].hex(), f".word {code[at:at + step].hex()}"))
            at += step
            continue
        name, ops = ins.mnemonic, ins.op_str
        text, goes, plain = f"{name} {ops}".strip(), (), True
        load = next((o for o in ins.operands if o.type == _ARM.ARM_OP_MEM and o.mem.base == _ARM.ARM_REG_PC
                     and not o.mem.index), None) if name.startswith("ldr") else None
        if load is not None:
            where = ((at + 4) & ~3 if thumb else at + 8) + load.mem.disp
            if 0 <= where <= size - 4:
                pool[where] = 4
                text = f"{name} {ops.split(',')[0]}, {value_of(where)}"
                if (start := inside(where)) is not None:  # a switch's table: addresses of this function, in a row
                    goes = tables.get(start) or _table(start, inside, size)
                    if goes:
                        tables[start] = goes
                        pool.update((start + 4 * i, 4) for i in range(len(goes)))
                        text = f"{name} {ops.split(',')[0]}, =table"
        elif name in ("bl", "blx") and ins.operands and ins.operands[0].type == _ARM.ARM_OP_IMM:
            goal = ins.operands[0].imm
            called = names.get(at) or (("", goal + base) if base is not None else ("", goal))
            text, plain = f"{name} {called[0] or hex(called[1] & 0xFFFFFFFF)}", False
        elif ins.group(capstone.CS_GRP_JUMP) and ins.operands and ins.operands[-1].type == _ARM.ARM_OP_IMM:
            goal = ins.operands[-1].imm
            plain = False
            if at in names:
                text = f"{name} {names[at][0]}"
            elif 0 <= goal < size:
                goes, text = (goal,), f"{name} {', '.join([*ops.split(', ')[:-1], '@'])}"
        reads, writes = ({ins.reg_name(r) for r in regs} for regs in ins.regs_access())
        plain = plain and not name.startswith(("str", "stm", "push", "pop", "b", "svc", "swi", "cmp", "cmn", "tst")) \
            and "pc" not in writes and "sp" not in writes
        out.append(Op(at, ins.size, name, ops, text, goes, frozenset(reads - {"cpsr", "apsr"}),
                      frozenset(writes - {"cpsr", "apsr"}), plain, listing=f"{name} {ops}".strip()))
        at += ins.size
    return _without_padding(out, pool, size)


def _table(start: int, inside, size: int) -> tuple[int, ...]:
    out = []
    while start % 4 == 0 and start + 4 <= size and (goal := inside(start)) is not None:
        out.append(goal)
        start += 4
    return tuple(out) if len(out) > 1 else ()


def _ends(op: Op) -> bool:
    """Whether nothing runs on past `op`."""
    return op.name in ("b", "b.n", "b.w", "bx") or op.writes & {"pc"} and op.name not in ("bl", "blx") or \
        op.name.startswith(("pop", "ldm")) and "pc" in op.operands


def _without_padding(ops: list[Op], pool: dict[int, int], size: int) -> list[Op]:
    """Without what the assembler put between a jump and the data (or the end) after it."""
    reached = {g for op in ops for g in op.goes}
    out: list[Op] = []
    for i, op in enumerate(ops):
        after = op.at + op.size
        if out and _ends(out[-1]) and op.at not in reached and (after in pool or after >= size) and \
                (op.text in ("movs r0, r0", "nop", "mov r8, r8", "andeq r0, r0, r0", "lsls r0, r0, #0")):
            continue
        out.append(op)
    return out


# ------------------------------------------------------------------------------------------------ the forms

def spelling(line: str) -> tuple[str, tuple[str, ...]]:
    """As asm_forms.spelling, with the names one Thumb instruction has: `add r1, r3, #0`, `adds r1, r3, #0` and
    `mov r1, r3`; `add r2, r2, #5` and `add r2, #5`; `mov r8, r8` and `nop`."""
    name, ops = asm_forms.spelling(line)
    name = name.removesuffix(".n").removesuffix(".w")
    if len(name) > 3 and name.endswith("s") and name[:-1] in _SETS_FLAGS:
        name = name[:-1]
    if name in ("add", "sub", "lsl") and len(ops) == 3 and ops[2] == "#0":
        name, ops = "mov", ops[:2]
    if len(ops) == 3 and ops[0] == ops[1]:
        ops = (ops[0], ops[2])
    if name == "mov" and ops == ("r8", "r8"):
        return "nop", ()
    return name, ops


_SETS_FLAGS = frozenset("mov add sub lsl lsr asr and orr eor mul neg mvn bic adc sbc ror rsb".split())


def same_instruction(written: str, original: str) -> bool:
    return asm_forms.same_instruction(written, original, spelling)


def _still(op: Op) -> str | None:
    """How `op` does nothing, or None."""
    name, ops = spelling(f"{op.name} {op.operands}")
    if name == "nop":
        return "nop"
    return "mov rN, rN" if name == "mov" and len(ops) == 2 and ops[0] == ops[1] else None


def _is_move(op: Op) -> bool:
    return spelling(f"{op.name} {op.operands}")[0] == "mov" and len(op.reads) == 1


_SYSTEM = re.compile(r"(?:mrs|msr|mcr|mrc|mcrr|mrrc|cdp|ldc|stc)\w*")


def _special(op: Op) -> str | None:
    """The use of a register C can't name in `op`, or None."""
    if _SYSTEM.fullmatch(op.name):
        return op.name
    if op.name.startswith(("mov", "add", "sub")):
        for who, where in (("reads", op.reads), ("writes", op.writes)):
            for reg in ("pc", "lr"):
                if reg in where and not (reg == "pc" and who == "writes"):
                    return f"{op.name.rstrip('s')} that {who} {reg}"
    return None


_KEPT = re.compile(r"\b(?:r8|sb|r9|sl|r10|fp|r11)\b")  # the high registers a function keeps for its caller (not ip)


def _saves(ops: list[Op]) -> dict[int, str]:
    """{index: "push"/"pop"} of the pushes and pops that are no part of the function's entry or exit."""
    entry = 0
    while entry < len(ops) and (ops[entry].name in ("push", "stmdb", "stmfd") or ops[entry].name in ("sub", "add")
                                and ops[entry].operands.startswith("sp") or ops[entry].name == "mov"
                                and _KEPT.search(ops[entry].operands)):
        entry += 1
    found = {i: "push" for i, op in enumerate(ops) if i >= entry and op.name == "push"}
    for i, op in enumerate(ops):
        if op.name != "pop" or "pc" in op.operands:
            continue
        rest = i + 1
        while rest < len(ops) and not _ends(ops[rest]) and (
                ops[rest].name == "pop" or ops[rest].name == "mov" and _KEPT.search(ops[rest].operands) or
                ops[rest].name == "add" and ops[rest].operands.startswith("sp")):
            rest += 1
        if rest >= len(ops) or not _ends(ops[rest]):
            found[i] = "pop"
    return found


def occurs(ops: list[Op], registers) -> set[tuple[str, str]]:
    """Every (reason, form) in a function's code: what it proves the compiler does emit, for one matched in plain C."""
    found = {(NEVER_EMITTED, _shape_at(ops, i)) for i in range(len(ops))}
    found |= {(NO_EFFECT, how) for op in ops if (how := _still(op))}
    found |= {(SPECIAL_REGISTER, how) for op in ops if (how := _special(op))}
    if any(op.name == "mov" and "lr" in op.writes for op in ops):
        found.add((PC_CALL, "a return address moved to lr"))
    if _saves(ops):
        found.add((SAVED_AROUND_CALL, "a push or pop in the middle of the function"))
    return found


_HIGH = re.compile(r"\b(?:r8|r9|sb|r10|sl|r11|fp|r12|ip)\b")
_LOW = re.compile(r"\br[0-7]\b")


def _shape(op: Op) -> str:
    text = _HIGH.sub("H", op.text.partition(" ")[2])
    return f"{op.name} {asm_forms._NUMBER.sub('N', _LOW.sub('R', re.sub(r'=.*', 'SYM', text)))}".strip() \
        if not op.name.startswith(("bl", "push", "pop", "ldm", "stm")) else op.name


JUMP_AWAY = "bx to a constant address, no return address made"


def _shape_at(ops: list[Op], i: int) -> str:
    """The form of `ops[i]`: its shape, but for a jump to a constant address, which is no return."""
    return JUMP_AWAY if _jumps_away(ops, i) else _shape(ops[i])


def _jumps_away(ops: list[Op], i: int) -> bool:
    """Whether `ops[i]` is `bx rN` to an address from the literal pool with lr left as it was: neither the return of an
    interworking function (`pop {r0}; bx r0`) nor a call (`mov lr, pc; bx r3`). Read in the instructions that always run
    before it; whatever they don't show is an ordinary `bx`, which any function matched in C disproves."""
    if ops[i].name != "bx" or not re.fullmatch(r"r\d+|sb|sl|fp|ip", ops[i].operands):
        return False
    if any("lr" in op.writes and op.name not in ("bl", "blx") for op in ops):  # (a return address, perhaps)
        return False
    reached = {g for op in ops for g in op.goes}
    goal = ops[i].operands
    while i > 0 and ops[i].at not in reached:
        i -= 1
        op = ops[i]
        if _ends(op) or op.goes or op.name.startswith("b") and op.name not in ("bic", "bics"):
            break
        if goal in op.writes:
            return op.name == "ldr" and "=" in op.text and not op.text.endswith("=table")
    return False


def forms(reason: str, ops: list[Op], covered: list[int]) -> set[tuple[str, str]]:
    """The forms the covered instructions are, for the reason given; ValueError says why they aren't."""
    mine = [ops[i] for i in covered]
    if reason == NO_EFFECT:
        if bad := next((op for op in mine if not _still(op)), None):
            raise ValueError(f"`{bad.listing}` does something: a delay is only instructions that change nothing")
        return {(reason, _still(op)) for op in mine}
    if reason == SPECIAL_REGISTER:
        if bad := next((op for op in mine if not _special(op)), None):
            raise ValueError(f"`{bad.listing}` uses no register C can't name")
        return {(reason, _special(op)) for op in mine}
    if reason == PC_CALL:
        _pc_call(mine)
        return {(reason, "a return address moved to lr")}
    if reason == SAVED_AROUND_CALL:
        _saved_around(ops, covered)
        return {(reason, "a push or pop in the middle of the function")}
    return {(NEVER_EMITTED, _shape_at(ops, i)) for i in covered}


def _pc_call(mine: list[Op]) -> None:
    """The moves of the arguments, then `mov rA, pc`, what is added to it, `mov lr, rA`, `bx rB` and a nop."""
    start = next((i for i, op in enumerate(mine) if op.name == "mov" and "pc" in op.reads), None)
    back = next((i for i, op in enumerate(mine) if op.name == "mov" and "lr" in op.writes), None)
    jump = next((i for i, op in enumerate(mine) if op.name == "bx" and op.operands != "lr"), None)
    if start is None or back is None or jump is None or not start <= back < jump:
        raise ValueError("these instructions make no return address from pc: that is `mov rN, pc`, `mov lr, rN` and "
                         "`bx rM`, in this order")
    for i, op in enumerate(mine):
        ok = (_is_move(op) or op.name == "ldr" and op.operands.partition(", ")[2].startswith("[sp")) if i < start else \
            (i in (start, back) or op.name.startswith(("add", "sub")) and "pc" not in op.writes) if i < jump else \
            i == jump or _still(op)
        if not ok:
            raise ValueError(f"`{op.listing}` is no part of the call: name only the return address, the jump and the "
                             "moves that put its arguments in place")


def _saved_around(ops: list[Op], covered: list[int]) -> None:
    saves = _saves(ops)
    pushes = [i for i in covered if saves.get(i) == "push"]
    pops = [i for i in covered if saves.get(i) == "pop"]
    if not pushes or not pops or pushes[-1] > pops[0]:
        raise ValueError("name the push before the call and the pop after it, both in the middle of the function (the "
                         "ones at its start and end are the compiler's own)")
    if not any(op.name in ("bl", "blx") for op in ops[pushes[-1] + 1:pops[0]]):
        raise ValueError("there is no call between that push and that pop")
    for i in covered:
        op = ops[i]
        if i not in pushes and i not in pops and not _is_move(op):
            raise ValueError(f"`{op.listing}` doesn't save or restore a register: name only the push, the pop and the "
                             "moves to and from the register they keep")
