"""Code as a list of instructions that two builds of a function can be compared by, and the forms a compiler never
emits: what the evidence for inline assembly is checked with (asm_evidence.py).

`Op` is one instruction with everything that only says where it was linked taken out: a branch keeps where it goes
apart from its text, a pc-relative load says the value it loads. `read` makes them from a disassembly, for every
processor; one with a reader of its own (ARM and Thumb, arm_forms.py: literal pools lie among the instructions) says so
in `Arch.asm_forms`, and names the forms it recognises. A processor without one has the form every processor has:
NEVER_EMITTED, an instruction or operand form that no function matched in plain C contains. With delay slots a jump and
the nops behind it are one form together (`unfilled_jumps`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

NEVER_EMITTED = "never_emitted"
REASONS = {
    NEVER_EMITTED: "an instruction or operand form the compiler never emits: none of the project's functions matched in "
                   "plain C has it",
}


@dataclass(frozen=True)
class Op:
    at: int                          # offset in the function
    size: int
    name: str                        # mnemonic
    operands: str
    text: str                        # what is compared: branch targets and pool places taken out
    goes: tuple[int, ...] = ()       # offsets in the function it branches to
    reads: frozenset = field(default=frozenset())
    writes: frozenset = field(default=frozenset())
    plain: bool = False              # only computes registers from registers, constants and memory
    padding: bool = False            # alignment the assembler put after a jump
    listing: str = ""                # as the original's listing shows it
    word: bytes = b""                # its bytes, where they are linked ones


_NUMBER = re.compile(r"(?<![\w$%])[-+]?#?[-+]?(?:0x[0-9a-fA-F]+|\d+)\b")
_SYMBOL = re.compile(r"<[^>]*>|%(?:hi|lo|gp_rel|got|call16)\([^)]*\)")


def read(fn, linked=False) -> list[Op]:
    """The instructions of an object's function, by its processor's disassembly (scoring.disassemble).
    `linked`: its code is linked (a ROM game's), so each instruction keeps its bytes too."""
    from .. import scoring

    out = []
    for ins in scoring.disassemble(fn):
        target = scoring._branch_target(ins, fn.name)
        operands, goes = ins.operands, ()
        if target is not None:
            where, start = target
            goes, operands = (where,), f"{operands[:start]}@"
        out.append(Op(ins.offset, max(1, len(ins.encoding)), ins.mnemonic, ins.operands,
                      f"{ins.mnemonic} {operands}".strip(), goes, listing=ins.text,
                      word=bytes(fn.code[ins.offset:ins.offset + len(ins.encoding)]) if linked else b""))
    return out


def shape(op: Op, registers: re.Pattern | None) -> str:
    """The form of an instruction: its mnemonic and what kind of thing each operand is."""
    text = _SYMBOL.sub("SYM", op.text.partition(" ")[2])
    if registers is not None:
        text = registers.sub("R", text)
    return f"{op.name} {_NUMBER.sub('N', text)}".strip()


_LOADS_ADDRESS = frozenset(("lui", "ori", "addiu", "addu", "or", "move", "li", "lw"))


def unfilled_jumps(ops: list[Op], registers: re.Pattern | None) -> dict[int, tuple[int, str]]:
    """{index of a jump or branch: (one past its last nop, the form)} where two or more nops follow it, on a processor
    with delay slots. The compiler or its assembler puts one nop in a slot it can't fill; a second one behind it is a
    form of its own though each of the instructions is common. Longer runs of ordinary instructions are not: nearly any
    five in a row occur only once in a game, whoever wrote them."""
    out = {}
    for i, op in enumerate(ops):
        if op.name == "nop" or not (op.goes or op.name in ("j", "jr", "jal", "jalr")):
            continue
        end = i + 1
        while end < len(ops) and ops[end].name == "nop":
            end += 1
        if end - i > 2:
            out[i] = end, "; ".join([shape(op, registers), *["nop"] * (end - i - 1)])
    return out


def jump_address(ops: list[Op], jump: int, covered: set[int]) -> set[int]:
    """The covered instructions right before a jump to a register that only make its address."""
    needed, out = set(re.findall(r"\$\w+", ops[jump].operands)[-1:]), set()
    for i in range(jump - 1, -1, -1):
        registers = re.findall(r"\$\w+", ops[i].operands)
        if i not in covered or ops[i].name not in _LOADS_ADDRESS or not registers or registers[0] not in needed:
            break
        out.add(i)
        needed = (needed - {registers[0]}) | set(registers[1:])
    return out


_WILD = re.compile(r"%\w*\d|%\w*\[\w+\]")
_MIPS_NAMES = ("zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra").split()


def _operand(text: str) -> str:
    text = re.sub(r"\s+", "", text.lower()).replace("%%", "%")
    text = re.sub(r"\$(\d+)\b", lambda m: "$" + _MIPS_NAMES[int(m[1])] if int(m[1]) < 32 else m[0], text)
    return re.sub(r"(?<![\w$%])(?:0x[0-9a-f]+|\d+)\b", lambda m: str(int(m[0], 0) if m[0].startswith("0x") else int(m[0])), text)


def spelling(line: str) -> tuple[str, tuple[str, ...]]:
    """(mnemonic, operands) of one written instruction, so two ways to write it compare equal."""
    name, _, rest = line.strip().replace("\t", " ").partition(" ")
    parts, depth, word = [], 0, ""
    for c in rest:
        depth += (c in "[({") - (c in "])}")
        if c == "," and not depth:
            parts.append(word)
            word = ""
        else:
            word += c
    if word.strip():
        parts.append(word)
    return name.lower().rstrip("."), tuple(map(_operand, parts))


def same_instruction(written: str, original: str, spell=spelling) -> bool:
    """Whether a line of inline assembly (operands may be %0, which the compiler fills in) can be this instruction."""
    (a, mine), (b, theirs) = spell(written), spell(original)
    if a != b or len(mine) != len(theirs):
        return False
    return all(re.fullmatch(".+".join(map(re.escape, _WILD.split(x))), y) is not None for x, y in zip(mine, theirs))


def same_mnemonic(written: str, original: str) -> bool:
    """For a processor whose assemblers write operands in two orders (x86): the mnemonic alone."""
    a, b = spelling(written)[0], spelling(original)[0]
    return a == b or (a[:-1] == b and a[-1:] in "bwlq")
