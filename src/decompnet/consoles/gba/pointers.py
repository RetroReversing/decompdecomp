"""Which words of a GBA ROM are addresses, proven by what the code does with them, so the export can write them as
names (export.py, export_build.py) and the game survives code that changes size.

A number that only looks like an address (graphics, sound, a packed constant) stays a number: a wrong name would corrupt
a modded build without a word. A word is proven when code loads it and reads or writes through it, calls or branches to
it, hands it to a function that does, or to a DMA register, the interrupt vector or a BIOS call that takes a pointer;
when it is compared with such an address (a loop's end); when code loads it and it is an address proven elsewhere, one the
project has named, or where a string starts; when it is a function's address with the Thumb bit that code
loads; when it sits in a ROM table whose entries the code reads and then uses; and when it is one of a switch's cases.

It reads each function alone (`arch/arm_flow.py`) and follows values through registers and stack slots. What a function
does with its arguments is kept as facts about them, applied at every call with the addresses passed.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field

import capstone
from capstone import arm as cs

from ...arch import arm_flow
from .split import BASE

# EWRAM and IWRAM. EWRAM repeats up the address space, and a program linked past its end has variables there
RAM = ((0x02000000, 0x02100000), (0x03000000, 0x03008000))
INTERRUPT_VECTOR = 0x03007FFC
DMA_ADDRESSES = frozenset(0x040000B0 + 12 * channel + half for channel in range(4) for half in (0, 4))
# The BIOS calls that take pointers: which of r0-r2 do
BIOS_POINTERS = {0x0B: (0, 1), 0x0C: (0, 1), 0x0E: (0, 1), 0x0F: (0, 1), 0x10: (0, 1, 2), 0x11: (0, 1), 0x12: (0, 1),
                 0x13: (0, 1), 0x14: (0, 1), 0x15: (0, 1), 0x16: (0, 1), 0x17: (0, 1), 0x18: (0, 1), 0x1A: (0,),
                 0x1F: (0,), 0x25: (0,)}
_MANY = 4  # more values than this in one register and they are a walk through a table, not a choice
_DEPTH = 3  # pointers to pointers to pointers: no further
_TABLE_LIMIT = 4096
_CALLER_SAVED = ("r0", "r1", "r2", "r3", "ip", "lr")


# A value is (root, offset, stride): the address `root + offset + i * stride` (stride 0: exactly one; None: an index
# nothing says the step of). The root is ("lit", a pool word's address), ("const", a number the instructions build),
# ("param", n), ("mem", value): what was read from that address, or ("index", scale): no address, a scaled index.


@dataclass
class Proof:
    """The addresses (of words) proven to hold addresses, what was loaded but not proven, the RAM addresses that are
    built into instructions (they can't move), and the spans a padding boundary must not fall in."""
    words: set[int] = field(default_factory=set)
    ends: set[int] = field(default_factory=set)  # of those, the ones only compared with: where something stops
    loaded: set[int] = field(default_factory=set)
    fixed_ram: set[int] = field(default_factory=set)
    calls: dict[int, int] = field(default_factory=dict)  # a `bl` in code the disassembly left as bytes -> its target
    glued: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class _Function:
    address: int
    thumb: bool
    flow: arm_flow.Flow
    facts: set = field(default_factory=set)  # (value rooted at a parameter, "data" or "code")
    stores: set = field(default_factory=set)  # (RAM address, value rooted at a parameter kept there)
    read_callees: dict | None = None  # call target -> what was known of it (`known_of`) at the last run; None: not run


class _Analysis:
    def __init__(self, image: bytes, functions: list[tuple[int, int, bool]], named=()):
        self.image = image
        self.named = frozenset(named)  # addresses the project has a name for
        self.end = BASE + len(image)
        self.entries = {address: thumb for address, _, thumb in functions}
        self.functions: dict[int, _Function] = {}
        self.proof = Proof()
        self.uses: set = set()  # (value, kind) whose root is a word or a number
        self.pairs: set = set()  # (word address, word address) compared or subtracted
        self.stored: dict[int, set] = {}  # RAM address -> values written there
        self.ram_used: dict[int, str] = {}  # RAM address whose content is used -> how
        self.called: set[int] = set()  # ROM addresses the code runs, read from a word
        self.found: set[int] = set()  # functions read here that the project doesn't list
        self.copies: set = set()  # (pool word of a ROM source, pool word of the RAM it is copied to)
        self._ranges: tuple = (None, [])  # copied_ranges(), and what it was worked out from
        self._slots: dict = {}  # slots() answers, for one settle(): nothing they read changes while it proves
        for address, size, thumb in functions:
            self.add(address, size, thumb)

    def size(self) -> tuple[int, int, int]:
        """How much is known: while it grows, another pass can say more."""
        return (sum(len(f.facts) + len(f.stores) for f in self.functions.values()), len(self.uses),
                sum(map(len, self.stored.values())))

    def add(self, address: int, size: int, thumb: bool) -> None:
        code = self.image[address - BASE:address - BASE + size]
        if address < BASE or not code:
            return
        if address in self.functions:  # read again (as ARM code): every caller looks at it afresh
            for function in self.functions.values():
                function.read_callees = None
        self.functions[address] = _Function(address, thumb, arm_flow.read(code, address, thumb))

    # ------------------------------------------------------------------------------------------ words and addresses

    def word(self, address: int) -> int | None:
        off = address - BASE
        if 0 <= off <= len(self.image) - 4 and not off & 3:
            return int.from_bytes(self.image[off:off + 4], "little")
        return None

    def is_address(self, value: int) -> bool:
        return any(low <= value < high for low, high in RAM) or BASE <= value <= self.end

    def is_code(self, value: int) -> bool:
        thumb = self.entries.get(value & ~1)
        return thumb is not None and bool(value & 1) == thumb

    def looks(self, value: int, kind: str) -> bool:
        """Whether a table's entry can be what the table is used as."""
        if kind == "code":
            return self.is_code(value) or self.prologue(value) or any(low <= value & ~1 < high for low, high in RAM)
        return self.is_address(value)

    def prologue(self, value: int) -> bool:
        """Whether `value` is the Thumb address of a `push {..., lr}`: a function the split may not list."""
        off = (value & ~1) - BASE
        return bool(value & 1) and 0xC0 <= off < len(self.image) - 1 and not off & 1 and self.image[off + 1] == 0xB5

    def base_of(self, root) -> int | None:
        if root[0] == "const":
            return root[1]
        if root[0] == "lit":
            return self.word(root[1])
        return None

    # ------------------------------------------------------------------------------------------------ one function

    def known_of(self, target: int) -> tuple[int, int] | None:
        """What a caller reads of the function at `target`: how many facts and stores it has (they only grow)."""
        callee = self.functions.get(target)
        return None if callee is None else (len(callee.facts), len(callee.stores))

    def run(self, function: _Function) -> None:
        """Follow one function's values. Everything it finds goes into sets, and all it reads that changes between
        passes is its callees' facts and stores: with those as they were, another run would find nothing new, so it is
        skipped (most functions, after the first pass)."""
        read = function.read_callees
        if read is not None and all(self.known_of(target) == known for target, known in read.items()):
            return
        function.read_callees = {}
        flow = function.flow
        if not flow.reached:
            return
        md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB if function.thumb else capstone.CS_MODE_ARM)
        md.detail = True
        decoded = {}
        for at, ins in flow.reached.items():
            raw = next(md.disasm(flow.code[at - flow.start:at - flow.start + ins.size], at, 1), None)
            if raw is not None:
                decoded[at] = raw
        states = {flow.start: {name: frozenset({(("param", i), 0, 0)}) for i, name in enumerate(("r0", "r1", "r2", "r3"))}}
        # pieces nothing leads to (a case the table reader missed) start knowing nothing
        work, seen = [flow.start], {}
        order = sorted(decoded)
        while True:
            while work:
                at = work.pop()
                raw, ins = decoded.get(at), flow.reached.get(at)
                if raw is None:
                    continue
                state = dict(states.get(at, {}))
                after = self.step(function, ins, raw, state)
                for target in self.successors(flow, ins, raw):
                    if target not in decoded:
                        continue
                    old = states.get(target)
                    new = after if old is None else _join(old, after)
                    if new != old and seen.get(target, 0) < 24:
                        seen[target] = seen.get(target, 0) + 1
                        states[target] = new
                        work.append(target)
            rest = next((a for a in order if a not in states), None)
            if rest is None:
                return
            states[rest] = {}
            work.append(rest)

    def successors(self, flow, ins, raw):
        if ins.target is not None and not ins.call:
            yield ins.target
        if ins.computed:
            for cases in flow.tables.values():
                yield from cases
        if not ins.ends:
            yield ins.address + ins.size

    def step(self, function: _Function, ins, raw, state: dict) -> dict:
        name, ops = ins.mnemonic, raw.operands
        conditional = raw.cc not in (cs.ARM_CC_AL, cs.ARM_CC_INVALID)
        before = dict(state)
        reg = raw.reg_name

        def get(operand) -> frozenset:
            if operand.type == cs.ARM_OP_IMM:
                return frozenset({(("const", operand.imm & 0xFFFFFFFF), 0, 0)})
            if operand.type != cs.ARM_OP_REG:
                return frozenset()
            values = state.get(reg(operand.reg), frozenset())
            if operand.shift.type == cs.ARM_SFT_LSL and operand.shift.value:
                return self.shifted(values, operand.shift.value)
            if operand.shift.type != cs.ARM_SFT_INVALID:
                return frozenset({(("index", 1), 0, 0)})
            return values

        def put(register, values) -> None:
            state[reg(register)] = _limit(values)

        def forget() -> None:
            for written in ins.writes:
                state.pop(written, None)

        if ins.literal is not None and name.startswith("ldr") and ops and ops[0].type == cs.ARM_OP_REG:
            word = self.word(ins.literal)
            if word is not None:
                value = (("lit", ins.literal), 0, 0)
                if self.is_address(word):
                    self.proof.loaded.add(ins.literal)
                    if self.is_code(word) and word & 1:
                        self.proof.words.add(ins.literal)  # a Thumb function's address, which no constant is
                put(ops[0].reg, {value})
                if reg(ops[0].reg) == "pc":
                    self.use(function, value, "code")
        elif name.startswith(("svc", "swi")) and ops:
            number = ops[0].imm if function.thumb else ops[0].imm >> 16
            for index in BIOS_POINTERS.get(number, ()):
                for value in state.get(f"r{index}", ()):
                    self.use(function, value, "data")
            forget()
            for register in _CALLER_SAVED[:4]:
                state.pop(register, None)
        elif name.startswith(("push", "pop", "stm", "ldm")):
            if name.startswith(("stm", "ldm")) and ops:
                for value in get(ops[0]):
                    self.use(function, value, "data")
                for register in ops[1:]:
                    if name.startswith("ldm"):
                        state.pop(reg(register.reg), None)
                if raw.writeback and reg(ops[0].reg) != "sp":
                    step = 4 * (len(ops) - 1)
                    put(ops[0].reg, {(root, off + step, stride) for root, off, stride in get(ops[0])})
            else:
                if name.startswith("pop"):
                    for register in ops:
                        state.pop(reg(register.reg), None)
                for slot in [k for k in state if k.startswith("sp+")]:
                    state.pop(slot)
        elif name.startswith(("ldr", "str")) and len(ops) >= 2 and ops[1].type == cs.ARM_OP_MEM:
            self.access(function, raw, state, get, put)
        elif ins.call:
            target = ins.target
            if name.startswith(("bx", "blx")) and ops and ops[0].type == cs.ARM_OP_REG:
                for value in get(ops[0]):
                    self.use(function, value, "code")
            elif target is not None:
                self.call(function, target, state)
            for register in _CALLER_SAVED:
                state.pop(register, None)
        elif name.startswith("bx") and ops:
            if not ins.returns and reg(ops[0].reg) != "lr":
                for value in get(ops[0]):
                    self.use(function, value, "code")
        elif name.startswith(("cmp", "cmn")) and len(ops) >= 2:
            self.pair(get(ops[0]), get(ops[1]))
        elif name.startswith(("mov", "cpy")) and len(ops) == 2 and ops[0].type == cs.ARM_OP_REG:
            values = get(ops[1])
            if reg(ops[0].reg) == "pc":
                if not ins.computed and not ins.returns:
                    for value in values:
                        self.use(function, value, "code")
            else:
                put(ops[0].reg, values)
        elif name.startswith("lsl") and len(ops) >= 2 and ops[-1].type == cs.ARM_OP_IMM:
            source = get(ops[1] if len(ops) == 3 else ops[0])
            put(ops[0].reg, self.shifted(source, ops[-1].imm))
        elif name.startswith(("add", "sub", "rsb", "orr")) and len(ops) >= 2 and ops[0].type == cs.ARM_OP_REG:
            a, b = (get(ops[1]), get(ops[2])) if len(ops) >= 3 else (get(ops[0]), get(ops[1]))
            if reg(ops[0].reg) == "sp":
                forget()
            elif name.startswith("add"):
                put(ops[0].reg, self.add_values(a, b))
            elif name.startswith("sub"):
                self.pair(a, b)
                number = self.number(b)
                if number is not None:
                    put(ops[0].reg, {(root, off - number, stride) for root, off, stride in a})
                else:
                    state.pop(reg(ops[0].reg), None)
            elif name.startswith("orr") and self.number(b) == 1:  # a Thumb bit put on a code address
                put(ops[0].reg, a)
            else:
                forget()
        elif name.startswith("mul") and len(ops) >= 2:
            a, b = (get(ops[1]), get(ops[2])) if len(ops) >= 3 else (get(ops[0]), get(ops[1]))
            number = self.number(a) or self.number(b)
            if number:
                put(ops[0].reg, {(("index", number), 0, 0)})
            else:
                forget()
        elif name.startswith(("tst", "teq")):
            pass
        else:
            forget()
        return _join(before, state) if conditional else state

    def number(self, values) -> int | None:
        """The one plain number a value set stands for, or None."""
        if len(values) != 1:
            return None
        root, off, stride = next(iter(values))
        base = self.base_of(root)
        return None if base is None or stride or self.is_address(base + off) else base + off

    def shifted(self, values, by: int) -> frozenset:
        number = self.number(values)
        if number is not None:
            return frozenset({(("const", (number << by) & 0xFFFFFFFF), 0, 0)})
        scale = max((root[1] for root, _, _ in values if root[0] == "index"), default=1)
        return frozenset({(("index", min(scale << by, 0x10000)), 0, 0)})

    def addressy(self, value) -> bool:
        root, off, _ = value
        if root[0] in ("param", "mem"):
            return True
        base = self.base_of(root)
        return base is not None and self.is_address(base + off)

    def add_values(self, a, b) -> frozenset:
        out = set()
        for first, second in ((a, b), (b, a)):
            for value in first:
                if not self.addressy(value):
                    continue
                root, off, stride = value
                if not second:
                    out.add((root, off, None))
                    continue
                for other_root, other_off, other_stride in second:
                    if other_root[0] == "index":
                        out.add((root, off, other_root[1] if stride == 0 else stride))
                        continue
                    base = self.base_of(other_root)
                    if base is not None and not self.is_address(base + other_off) and not other_stride:
                        number = base + other_off
                        out.add((root, off + (number - 0x100000000 if number >= 0x80000000 else number), stride))
                    elif root[0] == "param" and other_root[0] == "param":
                        out.add((root, off, None))
                    elif base is None or other_stride:
                        out.add((root, off, None))
        if out:
            return frozenset(out)
        x, y = self.number(a), self.number(b)
        if x is not None and y is not None:
            return frozenset({(("const", (x + y) & 0xFFFFFFFF), 0, 0)})
        # `(i << 1) + i` is three times i: an index's step adds up (a value nothing is known of counts once)
        first, second = ([root[1] for root, _, _ in side if root[0] == "index"] for side in (a, b))
        if not first and not second:
            return frozenset()
        return frozenset({(("index", min(max(first, default=1) + max(second, default=1), 0x10000)), 0, 0)})

    def access(self, function: _Function, raw, state: dict, get, put) -> None:
        name, ops, reg = raw.mnemonic, raw.operands, raw.reg_name
        load = name.startswith("ldr")
        width = 1 if name[3:4] == "b" or name[3:5] == "sb" else 2 if "h" in name[3:5] else 4
        mem = ops[1].mem
        base_name = reg(mem.base) if mem.base else None
        post = len(ops) == 3  # `ldr r3, [r0], #4`
        disp = 0 if post else mem.disp
        if base_name == "sp" and not mem.index:
            slot = f"sp+{disp}"
            if load:
                put(ops[0].reg, state.get(slot, frozenset()))
            elif width == 4:
                state[slot] = state.get(reg(ops[0].reg), frozenset())
            return
        if base_name == "pc":
            if load:
                state.pop(reg(ops[0].reg), None)
            return
        bases = state.get(base_name, frozenset()) if base_name else frozenset()
        addresses = set()
        if mem.index:
            index = state.get(reg(mem.index), frozenset())
            shift = ops[1].shift.value if ops[1].shift.type == cs.ARM_SFT_LSL else 0
            if shift:
                index = self.shifted(index, shift)
            addresses |= set(self.add_values(bases, index))
        else:
            addresses |= {(root, off + disp, stride) for root, off, stride in bases if root[0] != "index"}
        for address in addresses:
            if address[0][0] != "index":
                self.use(function, address, "data")
        if load:
            loaded = {(("mem", address), 0, 0) for address in addresses
                      if width == 4 and address[0][0] != "index" and _depth(address) < _DEPTH}
            if loaded:
                put(ops[0].reg, loaded)
            else:
                put(ops[0].reg, set())
            if reg(ops[0].reg) == "pc":
                for value in loaded:
                    self.use(function, value, "code")
        elif width == 4:
            values = state.get(reg(ops[0].reg), frozenset())
            for value, _, _ in values:  # words read from one lit address and written at another: a copy
                if value[0] == "mem" and value[1][0][0] == "lit":
                    self.copies.update((value[1][0][1], a[0][1]) for a in addresses if a[0][0] == "lit")
            for address in addresses:
                base = self.base_of(address[0])
                if base is None or address[2] != 0:
                    continue
                at = (base + address[1]) & 0xFFFFFFFF
                if at in DMA_ADDRESSES or at == INTERRUPT_VECTOR:
                    for value in values:
                        self.use(function, value, "code" if at == INTERRUPT_VECTOR else "data")
                elif any(low <= at < high for low, high in RAM):
                    for value in values:
                        self.keep(function, at, value)
        if post or raw.writeback:
            step = ops[2].imm if post and ops[2].type == cs.ARM_OP_IMM else mem.disp
            state[base_name] = frozenset((root, off + step, stride) for root, off, stride in bases)

    def keep(self, function: _Function, at: int, value) -> None:
        """A value written to a RAM variable: what is read through it later is read through this. No deeper than
        `_DEPTH`, an argument's too: a caller only adds to the depth, so a deeper one never proves anything, but
        functions that call each other nested theirs once more every pass (one game's import more than doubled what it
        held each time, past 3 GB, where this settles it at 0.4)."""
        if _depth(value) > _DEPTH:
            return
        if _root(value)[0] == "param":
            function.stores.add((at, value))
        elif _root(value)[0] == "lit":
            self.stored.setdefault(at, set()).add(value)

    def call(self, function: _Function, target: int, state: dict) -> None:
        function.read_callees.setdefault(target, self.known_of(target))
        callee = self.functions.get(target)
        if callee is None:
            return
        code = callee.flow.code
        if callee.thumb and len(code) >= 2 and code[1] == 0x47 and not code[0] & 0x87:  # `bx rN`: _call_via_rN
            register = (code[0] >> 3) & 0xF
            if register < 8:
                for value in state.get(f"r{register}", ()):
                    self.use(function, value, "code")
            return
        for value, kind in list(callee.facts):
            for passed in _substitute(value, state):
                self.use(function, passed, kind)
        for at, value in list(callee.stores):
            for passed in _substitute(value, state):
                self.keep(function, at, passed)

    def pair(self, a, b) -> None:
        for x in a:
            for y in b:
                if x[0][0] == "lit" and y[0][0] == "lit" and x[0] != y[0]:
                    self.pairs.add((x[0][1], y[0][1]))

    # --------------------------------------------------------------------------------------------------- the proofs

    def use(self, function: _Function, value, kind: str) -> None:
        """`value` is used as an address (`kind`: "data" read or written, "code" run)."""
        if _depth(value) > _DEPTH:
            return
        root = value[0]
        if root[0] == "index":
            return
        if _root(value)[0] == "param":
            function.facts.add((value, kind))
            return
        self.uses.add((value, kind))

    def resolve(self, value, kind: str, limits: list[int]) -> list[int]:
        """The concrete addresses a value stands for."""
        root, off, stride = value
        if root[0] == "mem":
            out = []
            for slot in self.slots(root[1], kind, limits):
                word = self.word(slot)
                if word is not None and (self.is_address(word) if not root[1][2] else self.looks(word, kind)):
                    out.append((word + off) & 0xFFFFFFFF)
            return out
        base = self.base_of(root)
        return [] if base is None else [(base + off) & 0xFFFFFFFF]

    def slots(self, address, kind: str, limits: list[int]) -> list[int]:
        """The words an address value reads: one, or a table's entries for as long as they can be what it is used as
        and nothing else the code names starts."""
        if (found := self._slots.get((address, kind))) is not None:
            return found
        out = self._slots[(address, kind)] = []
        for start in self.resolve(address, "data", limits):
            if not address[2]:
                out.append(start)
                continue
            after = bisect.bisect_right(limits, start)
            stop = limits[after] if after < len(limits) else self.end
            at = start
            for _ in range(_TABLE_LIMIT):
                word = self.word(self.rom_of(at))
                if word is None or at >= stop or word and not self.looks(word, kind):
                    break
                out.append(at)
                at += abs(address[2])
        return out

    def prove(self, value, kind: str, limits: list[int], seen: set | None = None) -> None:
        root = value[0]
        if root[0] == "const":
            at = (root[1] + value[1]) & 0xFFFFFFFF
            if any(low <= at < high for low, high in RAM):
                self.proof.fixed_ram.add(at)
        elif root[0] == "lit":
            word = self.word(root[1])
            if word is not None and self.is_address(word):
                self.proof.words.add(root[1])
                if kind == "code":
                    self.run_at(word + value[1])
        elif root[0] == "mem":
            self.prove(root[1], "data", limits, seen)
            # read from a RAM variable: what was stored there is what is used, at the same field
            seen = set() if seen is None else seen
            for at in self.resolve(root[1], "data", limits)[:64]:
                for held, offset, stride in list(self.stored.get(at, ())):
                    put = (held, offset + value[1], stride or value[2])
                    if put not in seen and len(seen) < 64:
                        seen.add(put)
                        self.prove(put, kind, limits, seen)
            for slot in self.slots(root[1], kind, limits):
                if (copied := self.rom_of(slot)) != slot:
                    self.ram_used[slot] = kind
                    slot = copied
                word = self.word(slot)
                if BASE <= slot < self.end:
                    # (one field that is read and then called is a function, listed or not; a table's end is judged)
                    if word is not None and (self.is_address(word) if not root[1][2] else self.looks(word, kind)):
                        self.proof.words.add(slot)
                        if kind == "code":
                            self.run_at(word + value[1])
                elif any(low <= slot < high for low, high in RAM):
                    self.ram_used[slot] = kind

    def text_at(self, address: int) -> bool:
        """Whether a string starts there, as compilers put one: on a word, after what ends before it, printable up to
        its NUL."""
        off = address - BASE
        if not 0xC0 < off < len(self.image) - 2 or off & 3 or self.image[off - 1] not in (0, 0xFF):
            return False
        end = self.image.find(b"\0", off, off + 256)
        return end - off >= 2 and all(32 <= c < 127 or c in (9, 10, 13) for c in self.image[off:end])

    def empty_at(self, address: int) -> bool:
        """An empty string among others in a table of them: the NUL of a zeroed word."""
        off = address - BASE
        return 0xC0 < off < len(self.image) - 4 and not off & 3 and not any(self.image[off - 1:off + 1])

    def run_at(self, target: int) -> None:
        if target & 1 and BASE <= target < self.end:
            self.called.add(target & ~1)

    def unlisted(self) -> bool:
        """Read the Thumb code the code calls through a word and the project lists no function for (an interrupt
        handler only a table names): its own literal pool holds addresses too. Whether there was any new."""
        starts = sorted(self.entries)
        new = sorted(self.called - self.found - set(self.entries))
        for address in new:
            self.found.add(address)
            after = bisect.bisect_right(starts, address)
            stop = min(starts[after] if after < len(starts) else self.end, address + 0x1000)
            if address not in self.functions:
                self.add(address, stop - address, True)
        return bool(new)

    def bare(self) -> bool:
        """Read the functions the split doesn't list and nothing names: a `push {..., lr}` right where another
        function's code and pool end. Their pools and switch tables hold addresses too."""
        starts = sorted({*self.entries, *self.functions})
        fresh = False
        for address in sorted(self.functions):
            function = self.functions[address]
            if not function.thumb:
                continue
            flow = function.flow
            end = max([a + i.size for a, i in flow.reached.items()] + [a + 4 for a in flow.pool], default=address)
            after = bisect.bisect_right(starts, address)
            stop = starts[after] if after < len(starts) else self.end
            for at in ((end + 1) & ~1, (end + 3) & ~3):
                off = at - BASE
                if at < stop and at not in self.functions and off + 2 <= len(self.image) and self.image[off + 1] == 0xB5:
                    self.add(at, min(stop - at, 0x1000), True)
                    self.found.add(at)
                    fresh = True
                    break
        return fresh

    def copied_ranges(self) -> list[tuple[int, int, int]]:
        """(RAM start, RAM end, ROM start) of each copy whose length the code shows. Worked out again only when a copy
        or a comparison is new (both sets only grow): working it out on every `rom_of` was most of a large game's
        export, 111 of 114 seconds of one pass, with 388 copies asked 400,000 times."""
        key = len(self.copies), len(self.pairs)
        if self._ranges[0] != key:
            compared: dict[int, list[int]] = {}
            for a, b in self.pairs:
                compared.setdefault(a, []).append(b)
                compared.setdefault(b, []).append(a)
            ranges = []
            for source, target in self.copies:  # (the set's own order: the first range that holds an address wins)
                start, to = self.word(source), self.word(target)
                if start is None or to is None or not (BASE <= start < self.end) or not any(l <= to < h for l, h in RAM):
                    continue
                end = min((e for at in compared.get(target, ()) if (e := self.word(at)) is not None and e > to), default=to)
                if end > to:
                    ranges.append((to, end, start))
            self._ranges = key, ranges
        return self._ranges[1]

    def rom_of(self, address: int) -> int:
        """Where a RAM address's first value is in the ROM, when a loop copies it there (.data); else the address."""
        for to, end, start in self.copied_ranges():
            if to <= address < end:
                return start + address - to
        return address

    def settle(self) -> None:
        self._slots = {}
        # where the code's own words point: a table stops where the next thing starts
        limits = sorted({*self.entries, *(word for at in self.proof.loaded
                                          if (word := self.word(at)) is not None and BASE <= word < self.end)})
        done: set = set()
        queue = set(self.uses)
        while queue:
            for value, kind in queue:
                self.prove(value, kind, limits)
                done.add((value, kind))
            queue = {(value, kind) for at, kind in self.ram_used.items() for value in self.stored.get(at, ())} - done
        used = set(self.proof.words)
        for a, b in self.pairs:
            for one, other in ((a, b), (b, a)):
                word = self.word(other)
                if one in used and word is not None and self.is_address(word):
                    self.proof.words.add(other)
                    # only ever compared, with a lower address: the end of what starts there
                    if other not in used and (self.word(one) or 0) < word:
                        self.proof.ends.add(other)
        # the code takes an address it is proven to use elsewhere (a variable passed where nothing is followed). Not a
        # region's own start, which code also compares with as a number
        known = {self.word(at) for at in self.proof.words} - {low for low, _ in RAM} - {BASE}
        self.proof.words.update(at for at in self.proof.loaded if (word := self.word(at)) in known
                                or word in self.named and word != BASE or self.text_at(word))
        # a run of Thumb functions' addresses where the code takes an address: a table of callbacks
        for at in [at for at in self.proof.words if self.word(at) is not None]:
            start = self.rom_of(self.word(at))
            if start < BASE:
                continue
            while (word := self.word(start)) is not None and (word & 1 and self.is_code(word) or self.text_at(word)
                                                             or start > self.rom_of(self.word(at)) and self.empty_at(word)):
                self.proof.words.add(start)
                if word & 1:
                    self.run_at(word)
                start += 4

    # ------------------------------------------------------------------------------------- what padding can't part

    def glue(self) -> None:
        """The spans (from, to] no padding may be put in: something in them reaches across by a distance."""
        spans = []
        for function in self.functions.values():
            flow = function.flow
            self.proof.words.update(a for table, cases in flow.tables.items()
                                    for a in range(table, table + 4 * len(cases), 4))
            for ins in flow.reached.values():
                if ins.literal is not None and BASE <= ins.literal < self.end:
                    spans.append((min(ins.address, ins.literal), max(ins.address, ins.literal)))
                # a `bl` moves with its name: where the disassembly left bytes, the export writes it (`calls`)
                bare = function.address in self.found and ins.call and function.thumb
                if bare and ins.target in self.entries and self.entries[ins.target]:
                    self.proof.calls[ins.address] = ins.target
                if ins.target is not None and (not ins.call or not function.thumb
                                               or bare and ins.address not in self.proof.calls):
                    spans.append((min(ins.address, ins.target), max(ins.address, ins.target)))
                after = ins.address + ins.size
                if not ins.ends and after not in flow.pool:  # runs on into the next instruction
                    spans.append((ins.address, after if after < flow.end else max(after, (flow.end + 3) & ~3)))
        merged: list[tuple[int, int]] = []
        for low, high in sorted(spans):
            if merged and low <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(high, merged[-1][1]))
            elif high > low:
                merged.append((low, high))
        self.proof.glued = merged


def _root(value):
    while value[0][0] == "mem":
        value = value[0][1]
    return value[0]


def _depth(value) -> int:
    depth = 0
    while value[0][0] == "mem":
        value, depth = value[0][1], depth + 1
    return depth


def _substitute(value, state: dict):
    """A callee's fact about its argument, said about what a caller passes."""
    root, off, stride = value
    if root[0] == "mem":
        for inner in _substitute(root[1], state):
            yield ("mem", inner), off, stride
        return
    for passed_root, passed_off, passed_stride in state.get(f"r{root[1]}", ()):
        yield passed_root, passed_off + off, passed_stride if not stride and stride is not None else stride


def _limit(values) -> frozenset:
    """A register walking a table holds a new offset each time round: one value with that step stands for them."""
    values = frozenset(values)
    if len(values) <= _MANY:
        return values
    offsets: dict = {}
    for root, off, stride in values:
        offsets.setdefault(root, []).append((off, stride))
    out = set()
    for root, found in offsets.items():
        steps = sorted({off for off, _ in found})
        if len(steps) == 1:
            out.add((root, steps[0], None if any(s is None for _, s in found) else max(s for _, s in found)))
        else:
            out.add((root, steps[0], min(b - a for a, b in zip(steps, steps[1:]))))
    return frozenset(sorted(out, key=repr)[:_MANY])  # (sorted: a set's order changes from run to run)


def _join(a: dict, b: dict) -> dict:
    out = dict(a)
    for key, values in b.items():
        old = out.get(key)
        out[key] = values if old is None else old if old is values else old | values
    for key, values in out.items():
        if len(values) > _MANY:
            out[key] = _limit(values)
    return out


def kin(image: bytes, functions: list[tuple[int, int, bool]], words) -> set[int]:
    """The words beside a proven address that hold one too: the other fields of a table of records nothing has read
    yet. A word outside every listed function's code, right before or after one that is proven, is an address when it
    is a listed Thumb function's address with its bit, or exactly what some proven address holds (the next record of a
    table of callbacks; the same list another scene points at). Repeated outwards, so a row of them is taken whole.
    Both halves matter: graphics can spell either number by chance, but not where a pointer already stands."""
    end = BASE + len(image)

    def word(at: int) -> int:
        return int.from_bytes(image[at - BASE:at - BASE + 4], "little")

    spans = sorted((address, address + size) for address, size, _ in functions)
    entries = {address | 1 for address, _, thumb in functions if thumb}
    # (not a region's start, which code also compares with as a number)
    targets = {value for at in words if BASE < (value := word(at)) < end}
    proven, found = set(words), set()
    todo = list(proven)
    while todo:
        at = todo.pop()
        for near in (at - 4, at + 4):
            if near in proven or not BASE <= near <= end - 4:
                continue
            inside = bisect.bisect_right(spans, (near, end)) - 1
            if inside >= 0 and near < spans[inside][1]:
                continue
            value = word(near)
            # (a byte four times over is a fill or a flat colour before it is a place)
            if value in entries or value in targets and value != (value & 0xFF) * 0x01010101:
                proven.add(near)
                found.add(near)
                todo.append(near)
    return found


def analyze(image: bytes, functions: list[tuple[int, int, bool]], check=lambda: None, named=()) -> Proof:
    """`functions`: (address, size, Thumb) of every function known; `named`: the addresses of the project's named
    data. The start-up code is read from the header's branch up to the first function."""
    analysis = _Analysis(image, functions, named)
    offset = int.from_bytes(image[:3], "little")
    start = BASE + 8 + ((offset - 0x1000000 if offset & 0x800000 else offset) << 2)
    stop = min((a for a, _, thumb in functions if thumb and a > start), default=BASE + len(image))
    stop = min(stop, start + 0x4000)
    startup = {start}
    if image[3] == 0xEA and start < stop:
        analysis.add(start, stop - start, False)
    for _ in range(12):  # until what functions do with their arguments stops growing
        before = analysis.size()
        for function in list(analysis.functions.values()):
            check()
            analysis.run(function)
        analysis.settle()
        # ARM code the start-up code only copies to RAM (an interrupt handler): reached as data, read as code
        fresh = {word for at in analysis.proof.words if (word := analysis.word(at)) is not None
                 and start < word < stop and not word & 3 and word not in startup
                 and (first := analysis.word(word)) is not None and first >> 28 == 0xE} if image[3] == 0xEA else set()
        for address in sorted(fresh):
            startup.add(address)
            analysis.add(address, stop - address, False)
        if not analysis.unlisted() | analysis.bare() and not fresh and before == analysis.size():
            break
    analysis.glue()
    proof = analysis.proof
    proof.loaded -= proof.words
    return proof
