"""What an ARM or Thumb function takes and reads through its arguments, from its code and from recorded real calls: the
`Arch.call_hints` reader for ARM, as arch/mips_call_hints.py is MIPS's, with the same hints.

AAPCS passes the first four words in r0-r3 (the GBA has no floating-point registers: a float is a word). The code says
which it reads before writing and which loads and stores it makes through them; a recording of real calls
(consoles/gba/emulator `read_recording`, with the function's bytes as `code`) adds the values they had. A recording is
anything with `.gpr` (r0-r14), `.pc`, `.thumb`, `.code` and `.read(address, width)`.
"""
from __future__ import annotations

import re

from . import arm_flow
from .mips_call_hints import _fits, _signed
from .mips_call_hints import lines as _lines

ARGS = ("r0", "r1", "r2", "r3")
# where a GBA pointer can point: EWRAM, IWRAM, the I/O registers, palette, VRAM, OAM and the cartridge
MEMORY = ((0x02000000, 0x02040000), (0x03000000, 0x03008000), (0x04000000, 0x04000400), (0x05000000, 0x05000400),
          (0x06000000, 0x06018000), (0x07000000, 0x07000400), (0x08000000, 0x0E000000))
_WIDTH = {"ldr": 4, "ldrh": 2, "ldrb": 1, "ldrsh": 2, "ldrsb": 1, "ldsh": 2, "ldsb": 1, "str": 4, "strh": 2, "strb": 1}
_ACCESS = re.compile(r"^(\w+), \[(\w+)(?:, #(-?0x[0-9a-f]+|-?\d+))?\]$")
_IMMEDIATE = re.compile(r"^#(-?0x[0-9a-f]+|-?\d+)$")
_CONDITION = re.compile(r"(?:eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le|al)$")


def _instructions(recording) -> list:
    flow = arm_flow.read(recording.code, recording.pc, recording.thumb)
    return [flow.reached[at] for at in sorted(flow.reached)]


def _name(ins) -> str:
    """The mnemonic without its condition and flag suffix (`lsls` → `lsl`, `movs` → `mov`)."""
    name = ins.mnemonic
    for base in ("ldrsh", "ldrsb", "ldsh", "ldsb", "ldrh", "ldrb", "ldr", "strh", "strb", "str"):
        if name.startswith(base):
            return base
    for base in ("mov", "lsl", "lsr", "asr", "add", "sub", "and"):
        if name in (base, base + "s") or name.startswith(base) and _CONDITION.fullmatch(name[len(base):]):
            return base
    return name


def _operands(ins) -> list[str]:
    return [part.strip() for part in ins.operands.split(",")]


def arg_use(instructions) -> list[int]:
    """The argument registers the code reads before it writes them, in the order of the code."""
    state: dict[str, str] = {}
    for ins in instructions:
        for reg in ARGS:
            if reg in ins.reads:
                state.setdefault(reg, "input")
        for reg in ARGS:
            if reg in ins.writes or ins.call:  # (a call leaves r0-r3 as it likes)
                state.setdefault(reg, "local")
    return [i for i, reg in enumerate(ARGS) if state.get(reg) == "input"]


def _walk(instructions):
    """(position, instruction, {register: (argument, offset)}) as the copies of the arguments stand before each."""
    alias = {reg: (i, 0) for i, reg in enumerate(ARGS)}
    for at, ins in enumerate(instructions):
        yield at, ins, alias
        if ins.call:
            alias = {r: v for r, v in alias.items() if r not in (*ARGS, "ip", "r12", "lr")}
            continue
        name, ops = _name(ins), _operands(ins)
        copy = None
        if name == "mov" and len(ops) == 2 and ops[1] in alias:
            copy = (ops[0], alias[ops[1]])
        elif name in ("add", "sub") and len(ops) in (2, 3) and (step := _IMMEDIATE.match(ops[-1])):
            source = ops[1] if len(ops) == 3 else ops[0]
            if source in alias:
                arg, offset = alias[source]
                copy = (ops[0], (arg, offset + int(step[1], 0) * (1 if name == "add" else -1)))
        for reg in ins.writes:
            alias.pop(reg, None)
        if copy:
            alias[copy[0]] = copy[1]


def narrowing(instructions) -> dict[int, str]:
    """{argument index: 'u8' | 'u16' | 's8' | 's16'}: an argument the code masks or sign-extends (`lsl #24; lsr #24`,
    `and #0xff`), which is how a narrow parameter reads in code."""
    out: dict[int, str] = {}
    for at, ins, alias in _walk(instructions):
        name, ops = _name(ins), _operands(ins)
        if len(ops) != 3 or ops[1] not in alias or alias[ops[1]][1]:
            continue
        index, amount = alias[ops[1]][0], _IMMEDIATE.match(ops[2])
        if index in out or not amount:
            continue
        value = int(amount[1], 0)
        if name == "and" and value in (0xFF, 0xFFFF):
            out[index] = "u8" if value == 0xFF else "u16"
        elif name == "lsl" and value in (24, 16):
            for follow in instructions[at + 1:at + 8]:
                after = _operands(follow)
                if _name(follow) in ("lsr", "asr") and len(after) == 3 and after[1] == ops[0] and after[2] == ops[2]:
                    out[index] = ("s" if _name(follow) == "asr" else "u") + ("8" if value == 24 else "16")
                    break
                if ops[0] in follow.writes or follow.call:
                    break
    return out


def field_accesses(instructions) -> list[dict]:
    """[{'arg', 'offset', 'width', 'kinds' ({'load', 'store'}), 'signed'}]: what the code loads and stores through each
    argument, a copy of it (and a constant added to it) followed."""
    found: dict[tuple, dict] = {}
    for _, ins, alias in _walk(instructions):
        name = _name(ins)
        if name not in _WIDTH or not (memory := _ACCESS.match(ins.operands)) or memory[2] not in alias:
            continue
        arg, base = alias[memory[2]]
        key = (arg, base + int(memory[3] or "0", 0), _WIDTH[name])
        entry = found.setdefault(key, {"kinds": set(), "signed": None})
        entry["kinds"].add("load" if name.startswith("ld") else "store")
        if name in ("ldrsh", "ldrsb", "ldsh", "ldsb"):
            entry["signed"] = True
        elif name in ("ldrh", "ldrb") and entry["signed"] is None:
            entry["signed"] = False
    return [{"arg": k[0], "offset": k[1], "width": k[2], "kinds": v["kinds"], "signed": v["signed"]}
            for k, v in sorted(found.items())]


def _pointer(value: int) -> bool:
    return any(low <= value < high for low, high in MEMORY)


def describe(values, width=4, signed=None):
    """As mips_call_hints.describe_ints, with the GBA's memory for what a pointer is."""
    values = [v & ((1 << (width * 8)) - 1) for v in values]
    if not values:
        return None
    if width == 4 and any(values) and all(v == 0 or _pointer(v) for v in values):
        return {"kind": "pointer", "samples": len(values), "distinct": len(set(values)), "null": values.count(0)}
    shown = [_signed(v, width) if width == 4 or signed else v for v in values]
    low, high = min(shown), max(shown)
    return {"kind": "zero" if not any(shown) else "integer", "min": low, "max": high, "samples": len(shown),
            "distinct": len(set(shown)), "negative": low < 0, "fits": _fits(low, high)}


def summarize(asm, recordings):
    """The hints for one function, in mips_call_hints.summarize's shape (read from the recordings' `code`, not `asm`)."""
    instructions = _instructions(recordings[0]) if recordings and recordings[0].code else []
    use = arg_use(instructions)
    out = {"calls": len(recordings), "count": max(use, default=-1) + 1, "narrow": narrowing(instructions), "ints": [],
           "floats": [], "fields": [], "float_args": []}
    for index in use:
        if found := describe([r.gpr[index] for r in recordings]):
            out["ints"].append({"arg": index, **found})
    for access in field_accesses(instructions):
        entry = {"arg": access["arg"], "offset": access["offset"], "width": access["width"], "float": False,
                 "kinds": sorted(access["kinds"])}
        if "load" in access["kinds"]:
            values = []
            for r in recordings:
                base = r.gpr[access["arg"]] & 0xFFFFFFFF
                if _pointer(base) and (got := r.read(base + access["offset"], access["width"])) is not None:
                    values.append(got)
            entry.update(describe(values, access["width"], access["signed"]) or {})
        out["fields"].append(entry)
    return out


def lines(hints):
    """The hints as sentences for the brief."""
    return _lines(hints, "r", "a pointer into memory")
