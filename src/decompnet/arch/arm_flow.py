"""What an ARM or Thumb function's bytes are: the instructions reached from its entry, the literal pools and jump
tables they read, and what neither covers.

ARM code keeps its constants between its instructions and Thumb instructions are two or four bytes, so a listing
can't be read off a word at a time as a MIPS one can: a pool word decodes as nonsense. `read` follows the code
instead. The GBA's listings of joined functions (consoles/gba/split.py) and the boundary review of ARM and Thumb code
(`boundary_facts`, app/boundary_evidence.py) both come from it.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from functools import lru_cache

import capstone

_IMMEDIATE = re.compile(r"#(0x[0-9a-f]+|\d+)$")
_BRANCH = re.compile(r"^(bl|b)(?:eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le|al)?$")
_LITERAL = re.compile(r"^(\w+), \[pc(?:, #(-?0x[0-9a-f]+|-?\d+))?\]$")
_READERS = {thumb: capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB if thumb else capstone.CS_MODE_ARM)
            for thumb in (False, True)}
for _md in _READERS.values():
    _md.detail = True  # the condition: `popne {pc}` returns only sometimes


@dataclass
class Ins:
    """One instruction. `target`: where a branch or call goes. `literal`: the pool word a load reads (an address)."""
    address: int
    size: int
    mnemonic: str
    operands: str
    target: int | None = None
    call: bool = False
    returns: bool = False
    ends: bool = False  # nothing falls through it: a return, a branch that is always taken
    computed: bool = False  # writes pc from a register or a table: a switch
    literal: int | None = None
    reads: frozenset = frozenset()  # registers, by name
    writes: frozenset = frozenset()

    @property
    def text(self) -> str:
        return f"{self.mnemonic} {self.operands}".strip()


@dataclass
class Flow:
    """Everything is by address. `reached` is the code; `pool` the words it loads or jumps through."""
    start: int
    code: bytes
    thumb: bool
    reached: dict[int, Ins] = field(default_factory=dict)
    pool: set[int] = field(default_factory=set)
    tables: dict[int, list[int]] = field(default_factory=dict)  # a switch's table -> its cases
    copied: dict[int, int] = field(default_factory=dict)  # the address the code has for a table -> where it is (_copied_table)
    unresolved: bool = False  # a computed jump whose table wasn't found: what isn't reached may be its cases
    image: bytes = b""  # the whole program and the address it starts at, for tables kept outside the function
    base: int = 0
    jumps: frozenset = frozenset()  # the `bl`s known to be jumps inside the function (read)

    @property
    def end(self) -> int:
        return self.start + len(self.code)

    def word(self, address: int) -> int:
        return int.from_bytes(self.code[address - self.start:address - self.start + 4], "little")

    def labels(self) -> set[int]:
        """Where the code inside goes to or loads from, inside it."""
        found = {i.target for i in self.reached.values() if i.target is not None and not i.call} | set(self.tables)
        found |= {i.literal for i in self.reached.values() if i.literal in self.pool}
        found |= {case for cases in self.tables.values() for case in cases}
        return {a for a in found if self.start <= a < self.end}

    def rows(self):
        """(address, size, Ins | None) over the whole extent: None for a pool word (4 bytes) or, one halfword at a
        time in Thumb code, bytes nothing reaches."""
        at = self.start
        while at < self.end:
            if at in self.pool:
                yield at, 4, None
                at += 4
                continue
            ins = self.reached.get(at)
            size = ins.size if ins else min(2 if self.thumb else 4, self.end - at)
            yield at, size, ins
            at += size


def decode(code: bytes, address: int, at: int, thumb: bool) -> Ins | None:
    """The instruction at `at`, or None when there is none. A four-byte Thumb instruction other than `bl` is a later
    processor's (Thumb-2): bytes that read as one on this code are data."""
    off = at - address
    if off < 0 or off + (2 if thumb else 4) > len(code):
        return None
    ins = _decoded(bytes(code[off:off + 4]), at, thumb)
    return copy.copy(ins)  # (a reader changes what it learns about one)


@lru_cache(maxsize=1 << 15)  # the GBA import reads the same code several times, and capstone's detail is slow
def _decoded(word: bytes, at: int, thumb: bool) -> Ins | None:
    raw = next(_READERS[thumb].disasm(word, at, 1), None)
    if raw is None or thumb and (raw.size != 2 and raw.mnemonic not in ("bl", "blx") or raw.mnemonic.startswith(("cb", "it"))):
        return None
    name, ops = raw.mnemonic, raw.op_str
    read, written = (frozenset(raw.reg_name(r) for r in regs) for regs in raw.regs_access())
    ins = Ins(at, raw.size, name, ops, reads=read, writes=written)
    always = raw.cc in (capstone.arm.ARM_CC_AL, capstone.arm.ARM_CC_INVALID)
    if (branch := _BRANCH.match(name)) and (found := _IMMEDIATE.search(ops)):
        ins.target = int(found[1], 0)
        ins.call = branch[1] == "bl"
        ins.ends = not ins.call and always
        return ins
    if name.startswith("blx"):
        ins.call = True
        return ins
    if name == "svc" and ops == "#0":  # the BIOS's SoftReset (GBA, DS): it starts the game again
        ins.ends = True
        return ins
    if name.startswith("bx"):
        ins.returns, ins.ends = ops == "lr", always
        return ins
    if name.startswith(("pop", "ldm")) and re.search(r"\bpc\b", ops):
        ins.returns, ins.ends = True, always
        return ins
    if re.match(r"pc\b", ops) and not name.startswith(("cmp", "cmn", "tst", "teq", "str", "push")):
        ins.returns = name.startswith("mov") and ops.endswith("lr")
        ins.computed, ins.ends = not ins.returns, always
        return ins
    if name.startswith("ldr") and (found := _LITERAL.match(ops)):
        base = (at + 4) & ~3 if thumb else at + 8
        ins.literal = base + int(found[2] or "0", 0)
    return ins


def read(code: bytes, address: int, thumb: bool, entries=(), image: bytes = b"", base: int = 0) -> Flow:
    """The function at `address`, followed from its start. `entries`: other addresses inside it known to be code (the
    starts of the pieces it was joined from), read when nothing before them leads there. `image` (loaded at `base`):
    the program, when a switch's table may lie outside the function (GCCs that put it with the read-only data)."""
    jumps: frozenset = frozenset()
    while True:
        flow = Flow(address, bytes(code), thumb, image=image, base=base, jumps=jumps)
        jump = _follow(flow, address)
        for entry in sorted(entries):
            # (a piece of nothing but zeros is the alignment after the function)
            if (jump is None and flow.start < entry < flow.end and any(flow.code[entry - address:]) and not flow.unresolved
                    and not _covered(flow, entry)):
                jump = _follow(flow, entry)
        if jump is None:
            return flow
        # Read as a call, it led into what follows it. Data read as code there loads "pool words" that lie over real
        # code, which then is never read (a 6,492-byte function was cut in five): start again, knowing it is a jump.
        jumps |= {jump}


def _covered(flow: Flow, address: int) -> bool:
    return any(a in flow.reached and a + flow.reached[a].size > address for a in range(address - 2, address + 1)) or \
        any(a in flow.pool for a in range(address - 3, address + 1))


def _follow(flow: Flow, start: int) -> int | None:
    """Reads the code from `start` on. The address of a `bl` read as a call that turns out to be a jump, if any."""
    work, jumps = [start], []
    while work or jumps:
        if not work:
            # tables last: what the rest of the code reads says where they are
            jump = jumps.pop()
            table = _arm_table(flow, jump) if not flow.thumb else _thumb_table(flow, jump)
            if table is None:
                flow.unresolved = True
                continue
            at, cases = table
            if _inside(flow, at, jump):
                flow.tables[at] = cases
                flow.pool.update(range(at, at + 4 * len(cases), 4))
            work += cases
            continue
        at, before = work.pop(), None
        while flow.start <= at < flow.end and at not in flow.reached and at not in flow.pool:
            ins = decode(flow.code, flow.start, at, flow.thumb)
            if ins is None or any(a in flow.pool for a in range(at + 1, at + ins.size)):
                break
            flow.reached[at] = ins
            if at in flow.jumps or _far_jump(flow, ins):
                ins.call, ins.ends = False, True
            # an interworking return: `pop {r0}; bx r0`
            if ins.mnemonic == "bx" and before and before.mnemonic == "pop" and before.operands == f"{{{ins.operands}}}":
                ins.returns = True
            # `mov lr, pc; bx rN` is this processor's call through a register: it comes back
            if ins.mnemonic == "bx" and ins.operands != "lr" and _sets_return(flow, at):
                ins.call, ins.returns, ins.ends = True, False, False
            if ins.literal is not None and at < ins.literal <= flow.end - 4:
                flow.pool.add(ins.literal)
            if ins.target is not None and not ins.call:
                work.append(ins.target)
            if ins.computed:
                jumps.append(ins)
            if ins.ends:
                break
            at, before = at + ins.size, ins
    # a pool word always wins: what read as code there was past a call that never returns
    for word in flow.pool:
        for a in range(word - 2, word + 4):
            if a in flow.reached and a + flow.reached[a].size > word:
                del flow.reached[a]
    # ... or past a `bl` that is a jump nearer than _far_jump takes for one (GCC guesses the distance from above)
    for at in sorted(flow.reached) if flow.thumb else ():
        ins = flow.reached[at]
        after = at + ins.size
        pad = after % 4 and flow.code[after - flow.start:after - flow.start + 2] == b"\0\0"
        if ins.call and (after + (2 if pad else 0) in flow.pool and _inner(flow, ins) or _far_jump(flow, ins)):
            return at
    return None


def _far_jump(flow: Flow, ins: Ins) -> bool:
    """Whether this Thumb `bl` is a jump inside the function: `b` reaches 2 KiB, and GCC writes a longer one as `bl`
    (the return address is saved by then). Nothing comes back to what follows it: a literal pool (_follow's last
    step), or code another branch leads to, or this is a call."""
    return (flow.thumb and ins.call and _inner(flow, ins) and not -2048 <= ins.target - ins.address - 4 <= 2046
            and not _is_leaf(flow, ins.target)
            and any(i.target == ins.address + ins.size and not i.call for i in flow.reached.values()))


def _is_leaf(flow: Flow, address: int) -> bool:
    """Whether the straight run from here returns through lr, which a function that saved it doesn't: a leaf, called."""
    for _ in range(64):
        ins = decode(flow.code, flow.start, address, True)
        if ins is None or ins.mnemonic == "pop":
            return False
        if ins.ends:
            return ins.returns
        address += ins.size
    return False


def _inner(flow: Flow, ins: Ins) -> bool:
    """Whether the instruction goes to code inside the function that doesn't open one of its own (`push {.., lr}`)."""
    return (ins.target is not None and flow.start < ins.target < flow.end
            and flow.code[ins.target - flow.start + 1:ins.target - flow.start + 2] != b"\xb5")


def _sets_return(flow: Flow, at: int) -> bool:
    """Whether the code right before the `bx` at `at` made the return address from pc: `mov lr, pc`, `add lr, pc, #0`,
    or, where `bx` has to come back to Thumb code, `mov r2, pc; adds r2, #5; mov lr, r2`. A `bx` right behind
    `mov ip, pc` is a call too: some games' ARM routines, kept in fast RAM, return through ip."""
    last = flow.reached.get(at - 2)
    if last and flow.thumb and last.mnemonic == "mov" and last.operands.replace(" ", "") in ("ip,pc", "r12,pc"):
        return True
    register = "lr"
    for _ in range(4):
        before = next((i for a in (at - 2, at - 4) if (i := flow.reached.get(a)) and a + i.size == at), None)
        if before is None or before.ends or before.call or before.target is not None:
            return False
        at = before.address
        if register not in before.writes:
            continue
        if before.mnemonic.startswith(("mov", "add")):
            parts = [part.strip() for part in before.operands.split(",")]
            if "pc" in parts[1:]:
                return True
            if before.mnemonic.startswith("add") and len(parts) == 2 and register != "lr":
                continue  # `adds r2, #5`: still the same register
            if before.mnemonic == "mov" and register == "lr" and len(parts) == 2:
                register = parts[1]
                continue
        return False
    return False


def _cases(flow: Flow, table: int) -> list[int] | None:
    """The addresses a table inside the function holds, up to the first case or other code after it; None when it
    isn't one."""
    cases, at = [], table
    # (code a branch reaches can stand between the table and its first case)
    code = min((a for a in flow.reached if a > table), default=flow.end)
    while at + 4 <= flow.end and at < min((c for c in cases if c > table), default=flow.end) and at != code:
        case = flow.word(at)
        if not flow.start <= case < flow.end or case % (2 if flow.thumb else 4) or table <= case < at + 4:
            return None
        cases.append(case)
        at += 4
    return cases if cases and at in (code, min((c for c in cases if c > table), default=None)) else None


def _inside(flow: Flow, table: int, jump: Ins) -> bool:
    """Whether a switch's table is part of the function: right after the jump, pool words between. Read without its
    real end (up to the next known function), a function's bytes can reach the read-only data and a table there."""
    return jump.address < table < flow.end and (not flow.image or table - jump.address < 0x400)


def _thumb_table(flow: Flow, jump: Ins) -> tuple[int, list[int]] | None:
    """agbcc's switch: `ldr rN, =table; adds; ldr rN, [rN]; mov pc, rN`, the table in the function after the jump."""
    loads = [i for a, i in flow.reached.items() if a < jump.address and i.literal in flow.pool]
    for load in sorted(loads, key=lambda i: -i.address):
        table = flow.word(load.literal)
        if _inside(flow, table, jump) and table % 4 == 0 and table not in flow.tables:
            if cases := _cases(flow, table) or _guarded_cases(flow, table, jump):
                return table, cases
        elif flow.image and jump.address - 24 < load.address and table % 4 == 0 and not flow.start <= table < jump.address:
            if cases := _guarded_cases(flow, table, jump) or _copied_table(flow, table, jump):
                return flow.copied.get(table, table), cases
    return None


def _copied_table(flow: Flow, table: int, jump: Ins) -> list[int] | None:
    """The cases of a switch in a program's second copy, which still holds the first one's addresses (a cartridge may
    hold its program twice, byte for byte): the table is right behind this jump, and the same code with the same table
    is as far from `table` as it is from there."""
    before = min(24, jump.address - flow.start)
    for at in range(jump.address + jump.size + -(jump.address + jump.size) % 4, min(jump.address + 0x400, flow.end - 4), 4):
        shift = at - table
        first, last = jump.address - before, at + 4
        home = first - shift - flow.base
        if home >= 0 and shift and flow.image[home:home + last - first] == flow.code[first - flow.start:last - flow.start] \
                and (cases := _guarded_cases(flow, at, jump, shift)):
            flow.copied[table] = at
            return cases
    return None


def _guarded_cases(flow: Flow, table: int, jump: Ins, shift: int = 0) -> list[int] | None:
    """The table's entries counted by the switch's range check (`cmp rN, #9` before the jump: ten), for a table that
    code of no case follows. `shift`: what the entries lack to be addresses here (_copied_table)."""
    for at in range(jump.address - 2, jump.address - 24, -2):
        ins = flow.reached.get(at)
        if ins is None or ins.mnemonic != "cmp" or not (found := _IMMEDIATE.search(ins.operands)):
            continue
        count = int(found[1], 0) + 1
        words, base = (flow.code, flow.start) if flow.start <= table < flow.end else (flow.image, flow.base)
        if table < base or table + 4 * count > base + len(words):
            return None
        cases = [int.from_bytes(words[table - base + 4 * i:table - base + 4 * i + 4], "little") + shift for i in range(count)]
        ok = all(flow.start <= case < flow.end and not case % 2 and not table <= case < table + 4 * count for case in cases)
        return cases if ok else None
    return None


def _arm_table(flow: Flow, jump: Ins) -> tuple[int, list[int]] | None:
    """GCC's switch: `ldr(ls) pc, [pc, rN, lsl #2]`, the table two instructions on."""
    if not re.match(r"pc, \[pc, r\d+, lsl #2\]", jump.operands):
        return None
    table = jump.address + 8
    cases = _cases(flow, table)
    return (table, cases) if cases else None


# ------------------------------------------------------------------------------------------------ boundary review

def entry_note(flow: Flow) -> str | None:
    """What the first straight run of code says against the entry being a function's start, or None: it uses a
    register that belongs to its caller before saving or setting it, or pops a return address nobody pushed.

    (arm.piece reads the code from end to end, tables included, and takes the way Thumb code saves r8-r11, `mov r7, r8;
    push {r7}`, for a use: it named 120 of one GBA game's matched functions.)"""
    kept = {"r4", "r5", "r6", "r7"} | (set() if flow.thumb else {"r8", "sb", "sl", "fp"})
    ready, saved, at = set(), False, flow.start
    while (ins := flow.reached.get(at)) is not None:
        if ins.mnemonic in ("push", "stmdb", "stmfd") or ins.mnemonic.startswith("str") and "[sp, #-" in ins.operands:
            saved = True
            ready |= ins.reads
        elif ins.returns and ins.mnemonic.startswith(("pop", "ldm")):
            return None if saved else ("Returns with what it pops without having pushed anything: the entry may be the "
                                       "end of the function before it.")
        elif not saved and (ins.mnemonic.startswith("pop") or ins.mnemonic.startswith("ldm") and "sp!" in ins.operands):
            # (`ldm sp, {r2, r3}` leaves sp as it is: arguments passed on the stack)
            return "Pops registers nobody pushed: the entry may be the end of the function before it."
        elif used := sorted((ins.reads & kept) - ready):
            return f"Uses {used[0]} before saving or setting it, so code before this entry may have set it up."
        ready |= ins.writes
        if ins.ends or ins.target is not None and not ins.call:
            return None
        at += ins.size
    return None


def boundary_facts(code: bytes, address: int, big_endian: bool, thumb: bool, image: bytes = b"", base: int = 0) -> dict:
    """What a function's own bytes say about its start and end, for a person or an agent to review: `lines`, one per
    instruction or data word (`arch.mips.boundary_instruction`'s keys, and `size`), and `notes`, [(address, text)],
    the ones that need a look first. Facts, never a verdict on who owns the bytes. `image`, `base`: as `read` takes them."""
    if big_endian or not code:
        return {"lines": [], "notes": []}
    flow = read(code, address, thumb, image=image, base=base)
    lines, unread = [], []
    for at, size, ins in flow.rows():
        reached = ins is not None
        if ins is None and at in flow.pool:
            text = f".4byte 0x{flow.word(at):08X}"
        elif ins is None:
            raw = decode(flow.code, address, at, thumb) if size > 1 else None
            text = (raw.text if raw is not None and raw.size == size else
                    ".byte " + ", ".join(f"0x{b:02X}" for b in flow.code[at - address:at - address + size]))
            unread.append(at)
        else:
            text = ins.text
        lines.append({"address": at, "size": size, "instruction": text, "delay_slot": False,
                      "return": reached and ins.returns, "call": reached and ins.call,
                      "target": ins.target if reached else None, "terminal": reached and ins.ends,
                      "reached": reached, "data": at in flow.pool})
    step = 2 if thumb else 4
    notes = []
    # (zero fill and the nop between functions are alignment, not code)
    filler = {0, 0x46C0} if thumb else {0, 0xE1A00000}

    def nothing(at):
        return int.from_bytes(flow.code[at - address:at - address + step], "little") in filler

    if all(nothing(at) for at in range(address, flow.end, step)):
        return {"lines": lines, "notes": [(address, "Every instruction here is alignment filler; it is probably no function.")]}
    falls = [i for i in flow.reached.values() if not i.ends and i.address + i.size == flow.end]
    for ins in falls:
        notes.append((ins.address, "The last instruction is a call: the function ends here only if that call never returns."
                      if ins.call else "The code runs on past the current end without a return or an unconditional branch: "
                      "the rest of the function may be the next entry."))
    for ins in sorted(flow.reached.values(), key=lambda i: i.address):
        if ins.literal is not None and flow.end - 4 < ins.literal:
            notes.append((ins.address, f"Loads a literal word at 0x{ins.literal:08X}, past the current end: the "
                          "function's literal pool belongs to it."))
            break
    if (why := entry_note(flow)) is not None:
        notes.append((address, why))
    stray = [a for a in unread if a + step <= flow.end and not nothing(a)]
    if stray and flow.unresolved:
        notes.append((stray[0], "A computed jump's cases could not be read, so code from here on that nothing else "
                      "reaches may be its cases."))
    elif stray:
        notes.append((stray[0], "Nothing in this function reaches the bytes from here on: another function may start "
                      "here, or they are data."))
    return {"lines": lines, "notes": notes}


def arm_boundary_facts(code: bytes, address: int, big_endian: bool = False) -> dict:
    return boundary_facts(code, address, big_endian, thumb=False)


def thumb_boundary_facts(code: bytes, address: int, big_endian: bool = False) -> dict:
    return boundary_facts(code, address, big_endian, thumb=True)
