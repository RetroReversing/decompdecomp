"""A matched function the compiler inlined into an ARM or Thumb function, written back as a call in the text m2c reads.

m2c prints an inlined body as the arithmetic it is: a random number's three multiplications on a global, twice, with the
stores where the scheduler left them, and no local edit of that C brings the function back. In the assembly the copy can
be told exactly. Both are read symbolically, so other registers, another order and a mask the compiler moved do not
matter: a run of the target's loads, stores and calls is the matched function's when each has the same address, value and arguments, with
its parameters standing for whatever the target passes, and when some register then holds its result. The copy becomes
`bl NAME`, and what only it needed goes.

Nothing is guessed. The matched function has to be one straight run of code without a frame of its own; the target's
loads, stores and calls have to be next to each other; and if anything left in the target still needs a value the copy
loaded, or a register the call would lose, the text stays as it was. Only the text given to m2c changes: the target and
the judge never see it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .arm_frames import _ALIASES, _BRANCH, _lines, _registers, _split

SHORTEST = 14   # instructions of a function worth calling: a shorter one is found where nobody wrote a call
REPEATS = 6     # copies of one function replaced in another
MASK = 0xFFFFFFFF
_ARGUMENTS = ("r0", "r1", "r2", "r3")
_LOST = {*_ARGUMENTS, "r12", "lr", "flags"}   # what a call may change
_KEPT = {f"r{n}" for n in range(4, 12)}
_ALL = {*(f"r{n}" for n in range(13)), "lr", "flags"}
_LOADS = {"ldr": 4, "ldrh": 2, "ldrb": 1, "ldrsh": -2, "ldsh": -2, "ldrsb": -1, "ldsb": -1}
_STORES = {"str": 4, "strh": 2, "strb": 1}
_TWO = {"add": "add", "sub": "sub", "mul": "mul", "and": "and", "orr": "or", "eor": "xor", "bic": "bic",
        "lsl": "shl", "lsr": "lsr", "asr": "asr", "ror": "ror"}
_BRANCHES = re.compile(r"^\s*(?:[.\w$]+:\s*)?(?:b(?:eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le|al)?(?:\.[nw])?|mov\s+pc\s*,.*)\s", re.M)
_WORD = re.compile(r"\.(?:4byte|word|long)\s+([^\s,]+)$")


@dataclass(frozen=True)
class Donor:
    """A matched function: its assembly, how many arguments it takes and whether it returns something."""
    name: str
    asm: str
    arguments: int
    returns: bool


def straight(asm: str) -> bool:
    """Whether a function branches nowhere: a quick look before anything is read, as most of a game's do."""
    return not _BRANCHES.search(asm)


@dataclass
class _Ins:
    line: int
    op: str = ""
    args: list[str] = field(default_factory=list)
    reads: set[str] = field(default_factory=set)
    writes: set[str] = field(default_factory=set)
    kind: str = "pure"          # pure, load, store, call, branch, return, frame (push, pop), unknown, dropped
    label: str = ""
    to: str = ""                # where a branch goes
    text: str = ""              # what a new instruction is written as


class _Values:
    """Values as numbers, equal when they are built alike: a sum of a sum, a mask nobody can see or the order of a
    product's factors makes no difference."""

    def __init__(self):
        self.nodes: list[tuple] = []
        self.known: dict[tuple, int] = {}
        self.fresh = 0

    def make(self, *node) -> int:
        if node not in self.known:
            self.known[node] = len(self.nodes)
            self.nodes.append(node)
        return self.known[node]

    def new(self) -> int:
        self.fresh += 1
        return self.make("unknown", self.fresh)

    def const(self, value: int) -> int:
        return self.make("const", value & MASK)

    def number(self, value: int) -> int | None:
        node = self.nodes[value]
        return node[1] if node[0] == "const" else None

    def many(self, op: str, *values: int) -> int:
        """A sum, product, `and`, `or` or `xor`: flat, its numbers folded into one, in a fixed order."""
        start = {"add": 0, "mul": 1, "and": MASK, "or": 0, "xor": 0}[op]
        number, rest = start, []
        for value in values:
            node = self.nodes[value]
            for one in node[1:] if node[0] == op else (value,):
                held = self.number(one)
                if held is None:
                    rest.append(one)
                else:
                    number = {"add": number + held, "mul": number * held, "and": number & held, "or": number | held,
                              "xor": number ^ held}[op] & MASK
        if op in ("mul", "and") and number == 0 or not rest:
            return self.const(number)
        if op == "and" and len(rest) == 1 and self.width(rest[0]) & ~number & MASK == 0:
            return rest[0]
        if op in ("and", "or"):
            rest = list(dict.fromkeys(rest))
        parts = sorted(rest) + ([self.const(number)] if number != start else [])
        return parts[0] if len(parts) == 1 else self.make(op, *parts)

    def width(self, value: int) -> int:
        """The bits a value can have set."""
        node = self.nodes[value]
        if node[0] == "const":
            return node[1]
        if node[0] == "mem" and node[2] in (1, 2):
            return (1 << 8 * node[2]) - 1
        if node[0] == "lsr" and (by := self.number(node[2])) is not None:
            return MASK >> by
        if node[0] == "and":
            return self.number(node[-1]) if self.number(node[-1]) is not None else MASK
        return MASK

    def shift(self, op: str, value: int, by: int) -> int:
        count, held = self.number(by), self.number(value)
        if count is None or not 0 <= count < 32:
            return self.make(op, value, by)
        if count == 0:
            return value
        if held is not None:
            signed = held - (1 << 32) if held >> 31 else held
            return self.const({"shl": held << count, "lsr": held >> count, "asr": signed >> count}.get(op, 0)) \
                if op != "ror" else self.make(op, value, by)
        node = self.nodes[value]
        seen = {"shl": MASK >> count, "lsr": MASK << count & MASK}.get(op)
        if seen is not None and node[0] == "and" and (mask := self.number(node[-1])) is not None and seen & ~mask == 0:
            return self.shift(op, self.many("and", *node[1:-1]), by)  # (a mask of bits the shift drops anyway)
        if op == "lsr" and node[0] == "shl" and node[2] == by:
            return self.many("and", node[1], self.const(MASK >> count))
        return self.make(op, value, by)

    def two(self, op: str, a: int, b: int) -> int:
        if op in ("add", "mul", "and", "or", "xor"):
            return self.many(op, a, b)
        if op == "sub":
            return self.many("add", a, self.many("mul", b, self.const(MASK)))
        if op == "bic":
            return self.many("and", a, self.many("xor", b, self.const(MASK)))
        return self.shift(op, a, b)


def _read(asm: str) -> tuple[list[_Ins], dict[str, str]]:
    """(the instructions with their labels, {pool label: its word})."""
    items, pool = [], {}
    for number, label, text in _lines(asm):
        if word := _WORD.match(text):
            if label:
                pool[label] = word[1]
            items.append(_Ins(number, kind="data", label=label))
            continue
        ins = _Ins(number, label=label)
        items.append(ins)
        if not text:
            ins.kind = "none"
            continue
        if text.startswith("."):
            ins.kind = "data"  # (padding after the return, or code the split could not read)
            continue
        op, operands = _split(text)
        ins.op, ins.args = op, [p.strip() for p in re.split(r",(?![^\[{]*[\]}])", operands)]
        _describe(ins, operands)
    return items, pool


def _plain(op: str) -> str:
    """`adds` as `add`: whether it sets the flags is told apart."""
    return op[:-1] if op.endswith("s") and op[:-1] in {*_TWO, "mov", "mvn", "neg", "rsb"} else op


def _summed(address: str) -> bool:
    """Whether an address is a plain sum of registers and numbers, all `_evaluate` reads. ARM code also has a shifted or
    a subtracted index (`[r1, r2, lsl #2]`, `[r1, -r2]`): a crash report's IndexError stopped every machine draft."""
    return all(re.fullmatch(r"r\d+|sb|sl|fp|ip|lr|#-?\w+", part.strip()) for part in address.strip("[] ").split(","))


def _describe(ins: _Ins, operands: str) -> None:
    op, registers = _plain(ins.op), _registers(operands)
    if ins.op in ("bl", "blx"):
        ins.kind, ins.to = "call", operands
        ins.reads, ins.writes = {*_ARGUMENTS, *registers}, set(_LOST)
    elif ins.op == "bx" or ins.op == "pop" and "pc" in registers:
        ins.kind, ins.reads = "return", {"r0", "r1", *registers, *_KEPT}
    elif branch := _BRANCH.match(ins.op):
        ins.kind, ins.to = "branch", operands
        ins.reads = set() if branch[1] in (None, "al") else {"flags"}
    elif ins.op in ("push", "pop"):
        ins.kind = "frame"
        setattr(ins, "reads" if ins.op == "push" else "writes", set(registers))
    elif "sp" in registers or "pc" in registers:
        ins.kind, ins.reads = "unknown", set(_ALL)
    elif ins.op in ("cmp", "cmn", "tst"):
        ins.reads, ins.writes = set(registers), {"flags"}
    elif ins.op in _LOADS and len(ins.args) == 2:
        ins.kind = "load" if "[" in ins.args[1] else "pure"
        if "!" in operands or ins.kind == "load" and not _summed(ins.args[1]):
            ins.kind, ins.reads, ins.writes = "unknown", set(_ALL), {registers[0]}  # (`_always` asks what it sets)
        else:
            ins.reads, ins.writes = set(_registers(ins.args[1])) if "[" in ins.args[1] else set(), {registers[0]}
    elif ins.op in _STORES and len(ins.args) == 2 and "[" in ins.args[1] and "!" not in operands \
            and _summed(ins.args[1]):
        ins.kind, ins.reads = "store", set(registers)
    elif (op in ("mov", "mvn", "neg") and len(ins.args) == 2 or op in _TWO and len(ins.args) in (2, 3)) \
            and all(re.fullmatch(r"r\d+|sb|sl|fp|ip|lr|#-?\w+", a) for a in ins.args) and not ins.args[0].startswith("#"):
        given = ins.args[1:] if len(ins.args) == 3 or op in ("mov", "mvn", "neg") else ins.args
        ins.reads, ins.writes = set(_registers(",".join(given))), {registers[0]}
        if ins.op.endswith("s") and ins.op != op:
            ins.writes.add("flags")
    else:
        ins.kind, ins.reads = "unknown", set(_ALL)


@dataclass
class _Block:
    """A straight run evaluated: its memory accesses, what each instruction wrote, and what the registers hold after."""
    effects: list[tuple] = field(default_factory=list)   # (item, kind, size, address, value)
    wrote: list[tuple[int, str, int]] = field(default_factory=list)
    before: dict[int, dict[str, int]] = field(default_factory=dict)
    end: dict[str, int] = field(default_factory=dict)


def _evaluate(items, first: int, last: int, pool: dict[str, str], values: _Values, always: dict[str, int]) -> _Block:
    out, held = _Block(), dict(always)

    def of(word: str) -> int:
        if word.startswith("#"):
            return values.const(int(word[1:], 0))
        name = _registers(word)[0]
        return held.setdefault(name, values.make("in", name))

    def word_of(label: str) -> int:
        word = pool.get(label.lstrip("="), label[1:] if label.startswith("=") else "")
        try:
            return values.const(int(word, 0))
        except ValueError:
            return values.make("symbol", word) if word else values.new()

    for at in range(first, last):
        ins = items[at]
        out.before[at] = dict(held)
        made = None
        op = _plain(ins.op)
        if ins.kind in ("load", "store"):
            inside = [p.strip() for p in ins.args[1].strip("[] ").split(",")]
            address = values.many("add", *(of(p) for p in inside if p))
            size = (_LOADS if ins.kind == "load" else _STORES)[ins.op]
            if ins.kind == "load":
                made = values.make("mem", len(out.effects), size)
            out.effects.append((at, ins.kind, size, address, None if ins.kind == "load" else of(ins.args[0])))
        elif ins.kind == "pure" and ins.op == "ldr":
            made = word_of(ins.args[1])
        elif ins.kind == "pure" and "flags" != next(iter(ins.writes), "flags") or ins.kind == "pure" and len(ins.writes) > 1:
            given = [of(a) for a in ins.args[1:]]
            if op == "mov":
                made = given[0]
            elif op == "mvn":
                made = values.many("xor", given[0], values.const(MASK))
            elif op == "neg":
                made = values.many("mul", given[0], values.const(MASK))
            elif op in _TWO:
                made = values.two(_TWO[op], *(given if len(given) == 2 else [of(ins.args[0]), given[0]]))
        elif ins.kind == "call" and ins.op == "bl":
            # its size is its name, its address and value nothing: `_Match.call` compares what it is given
            made = values.make("mem", len(out.effects), "result")
            out.effects.append((at, "call", ins.to, None, None))
        elif ins.kind in ("call", "unknown"):
            out.effects.append((at, "unknown", 0, None, None))
        for name in ins.writes if ins.kind != "unknown" else _ALL:
            if name == "flags":
                continue
            if ins.kind == "call" and name != "r0":
                held[name] = values.make("lost", at)
            else:
                held[name] = made if made is not None else values.new()
            out.wrote.append((at, name, held[name]))
    out.end = held
    return out


class _Match:
    """The matched function's values found in the target's: {parameter: the target's value}."""

    def __init__(self, theirs: _Values, ours: _Values, shift: int, arguments: int):
        self.theirs, self.ours, self.shift = theirs, ours, shift
        self.parameters = _ARGUMENTS[:arguments]

    def same(self, d: int, t: int, bound: dict) -> dict | None:
        a, b = self.theirs.nodes[d], self.ours.nodes[t]
        if a[0] == "in":
            if a[1] not in self.parameters:
                return None
            if a[1] in bound:
                return bound if bound[a[1]] == t else None
            return {**bound, a[1]: t}
        if a[0] == "mem":
            return bound if b[0] == "mem" and b[1] == a[1] + self.shift and b[2] == a[2] else None
        if a[0] in ("const", "symbol"):
            return bound if a == b else None
        if a[0] in ("unknown", "lost"):
            return None
        if a[0] == "add" and len(a) == 3 and self.theirs.nodes[a[1]][0] == "in" and self.theirs.number(a[2]) is not None:
            # a member of a record the target reaches at another offset: its address is the parameter's plus the member's
            return self.same(a[1], self.ours.many("add", t, self.ours.const(-self.theirs.number(a[2]))), bound)
        if a[0] != b[0] or len(a) != len(b):
            return None
        if a[0] in ("add", "mul", "and", "or", "xor"):
            return self.any_order(a[1:], b[1:], bound)
        for one, other in zip(a[1:], b[1:], strict=True):
            bound = self.same(one, other, bound)
            if bound is None:
                return None
        return bound

    def call(self, theirs: dict[str, int], ours: dict[str, int], bound: dict) -> dict | None:
        """The arguments of one call: what the matched function set, or passes on from its own."""
        for name in _ARGUMENTS:
            given = theirs.get(name)
            if given is None and name in self.parameters:
                given = self.theirs.make("in", name)
            if given is None or self.theirs.nodes[given][0] in ("unknown", "lost"):
                continue
            there = ours.get(name)
            bound = self.same(given, self.ours.make("in", name) if there is None else there, bound)
            if bound is None:
                return None
        return bound

    def any_order(self, a: tuple, b: tuple, bound: dict) -> dict | None:
        if not a:
            return bound
        # (what holds a parameter could be anything: the others first)
        first = min(range(len(a)), key=lambda k: self.theirs.nodes[a[k]][0] == "in")
        for k, other in enumerate(b):
            found = self.same(a[first], other, bound)
            if found is not None:
                found = self.any_order(a[:first] + a[first + 1:], b[:k] + b[k + 1:], found)
                if found is not None:
                    return found
        return None


def _live(items: list[_Ins], called: dict[str, int], calls_read: bool = True) -> list[set[str]]:
    """The registers read after each instruction before they are written. A call reads its arguments: as many as a
    function in `called` takes, else all four, or none without `calls_read`."""
    labels = {ins.label: k for k, ins in enumerate(items) if ins.label}
    before = [set() for _ in range(len(items) + 1)]
    after = [set() for _ in items]
    changed = True
    while changed:
        changed = False
        for k in range(len(items) - 1, -1, -1):
            ins = items[k]
            if ins.kind == "return":
                out = set()
            elif ins.kind == "branch":
                out = set(before[labels[ins.to]]) if ins.to in labels else set(_ALL)
                if "flags" in ins.reads:
                    out |= before[k + 1]
            else:
                out = set(before[k + 1])
            reads = ins.reads
            if ins.kind == "call":
                taken = called.get(ins.to, 4 if calls_read else 0)
                reads = (reads - set(_ARGUMENTS)) | set(_ARGUMENTS[:taken])
            into = (out - ins.writes) | reads
            if out != after[k] or into != before[k]:
                after[k], before[k], changed = out, into, True
    return after


def _drop_dead(items: list[_Ins], called: dict[str, int]) -> None:
    """Instructions whose results nothing reads go, a label they stand at stays."""
    while True:
        after, dead = _live(items, called), False
        for ins, needed in zip(items, after, strict=True):
            if ins.kind in ("pure", "gone") and ins.writes and not ins.writes & needed:
                ins.kind, ins.text, ins.reads, ins.writes, dead = "dropped", "", set(), set(), True
        if not dead:
            return


def _always(items: list[_Ins], pool: dict[str, str], values: _Values) -> dict[str, int]:
    """Registers that hold one number wherever they are set (loaded before a loop, say), but for the return's `pop`."""
    seen: dict[str, set[int | None]] = {}
    saving, leaving = max((k for k, ins in enumerate(items) if ins.op == "push"), default=0), False
    for at, ins in enumerate(items):
        # (the caller's r8-r11 are saved through low registers and put back from them: neither is a use)
        leaving = (leaving or ins.op == "pop") and not ins.label and ins.kind != "return"
        if ins.kind in ("frame", "none", "data", "dropped") or leaving or at < saving and ins.reads & _KEPT:
            continue
        one = _evaluate(items, at, at + 1, pool, values, {})
        for name in ins.writes & _KEPT:
            made = one.end.get(name)
            seen.setdefault(name, set()).add(made if made is not None and values.nodes[made][0] in ("const", "symbol") else None)
    return {name: next(iter(found)) for name, found in seen.items() if len(found) == 1 and None not in found}


def _blocks(items: list[_Ins]):
    start = 0
    for at, ins in enumerate(items):
        if ins.label and at > start:
            yield start, at
            start = at
        if ins.kind in ("branch", "return", "data"):
            yield start, at
            start = at + 1
    yield start, len(items)


class _Source:
    """A donor read once: its accesses, its result and the numbers it loads."""

    def __init__(self, donor: Donor):
        self.donor, self.values, self.effects, self.result, self.numbers = donor, _Values(), [], None, set()
        items, pool = _read(donor.asm)
        code = [ins for ins in items if ins.kind not in ("none", "data")]
        end = next((k for k, ins in enumerate(items) if ins.kind == "return"), None)
        self.usable = (end is not None and len(code) >= SHORTEST and donor.arguments <= 4 and not any(
            ins.kind in ("branch", "unknown") or ins.op == "blx" for ins in items) and not any(
            ins.kind not in ("none", "data") for ins in items[end + 1:]) and not any(
            ins.label and ins.kind != "data" for ins in items[2:end]))
        if not self.usable:
            return
        block = _evaluate(items, 0, end, pool, self.values, {})
        self.effects, self.before, self.kinds = block.effects, block.before, [e[1:3] for e in block.effects]
        if donor.returns:
            self.result = block.end.get("r0")
            self.usable = self.result is not None and self.values.nodes[self.result][0] not in ("unknown", "lost", "in", "const")
        self.usable = self.usable and bool(self.effects)
        self.numbers = {word for word in pool.values()}


class _Target:
    """The function being searched, evaluated once for all donors."""

    def __init__(self, items: list[_Ins], pool: dict[str, str]):
        self.items, self.values = items, _Values()
        always = _always(items, pool, self.values)
        self.blocks = [(last, _evaluate(items, first, last, pool, self.values, always)) for first, last in _blocks(items)]
        self.blocks = [(last, block, [e[1:3] for e in block.effects]) for last, block in self.blocks if block.effects]


def _replace_one(target: _Target, source: _Source, called) -> list[_Ins] | None:
    donor, wanted, kinds = source.donor, source.effects, source.kinds
    items, values = target.items, target.values
    for last, block, there in target.blocks:
        for start in range(len(there) - len(kinds) + 1):
            if there[start:start + len(kinds)] != kinds:
                continue
            match, bound = _Match(source.values, values, start, donor.arguments), {}
            for (at, kind, _, address, value), (here, _, _, reached, stored) in zip(
                    wanted, block.effects[start:start + len(wanted)], strict=True):
                if kind == "call":
                    bound = match.call(source.before[at], block.before[here], bound)
                else:
                    bound = match.same(address, reached, bound)
                    if bound is not None and value is not None:
                        bound = match.same(value, stored, bound)
                if bound is None:
                    break
            if bound is None:
                continue
            copied = [e[0] for e in block.effects[start:start + len(wanted)]]
            place, into = copied[-1], None
            if donor.returns:
                # (the result can be made before the last store, or after it)
                for at, name, value in block.wrote:
                    found = match.same(source.result, value, bound) if at > copied[0] else None
                    if found is not None:
                        place, into, bound = max(place, at), name, found
                        break
                if into is None or any(name == into and at > place - 1 and at < place for at, name, _ in block.wrote):
                    continue
            if new := _with_call(items, place, copied, donor, bound, into, block, last, values, called):
                return new
    return None


def _with_call(items, place, copied, donor, bound, into, block, last, values, called) -> list[_Ins] | None:
    held = block.before.get(place + 1, block.end if place + 1 >= last else {})
    # a parameter the copy never used can't be told
    if set(bound) != set(_ARGUMENTS[:donor.arguments]):
        return None
    moves = []
    for name in sorted(bound):
        number, where = values.number(bound[name]), [r for r, v in held.items() if v == bound[name] and r != into]
        if number is not None:
            moves.append((name, None, f"ldr {name}, =0x{number:X}"))
        elif where:
            moves.append((name, name if name in where else min(where), ""))
        else:
            return None
    moves = [m for m in moves if m[0] != m[1]]
    if any(m[1] in {n[0] for n in moves} for m in moves):  # (arguments that change places)
        return None
    new = [_Ins(i.line, i.op, i.args, set(i.reads), set(i.writes), i.kind, i.label, i.to, i.text) for i in items]
    for at in copied:
        # (a load's or a call's register is watched: whatever still reads it needs a value that is gone)
        new[at].kind, new[at].reads = "dropped" if new[at].kind == "store" else "gone", set()
        new[at].writes = new[at].writes - (_LOST - {"r0"} if new[at].op == "bl" else set())
    # what the call would lose is loaded again when it is a number; anything else that is read later can't be kept
    explicit, every = _live(new, called, calls_read=False)[place], _live(new, called)[place]
    again = []
    for name in sorted((every & _LOST) - {into, "flags"}):
        value = held.get(name)
        if value is not None and values.nodes[value][0] == "lost":
            continue  # (an earlier call has taken it already)
        if name not in explicit:
            # read by a later call at most: an argument set before the copy, unless something read it since
            set_at = max((at for at, reg, _ in block.wrote if reg == name and at <= place), default=min(block.before) - 1)
            if any(name in items[k].reads for k in range(set_at + 1, place + 1)):
                continue
        number = values.number(value) if value is not None else None
        if number is None:
            return None
        again.append((name, number))
    if "flags" in explicit:
        return None
    line = items[place].line
    put = [_Ins(line, kind="pure", reads=set() if b is None else {b}, writes={a}, text=t or f"mov {a}, {b}") for a, b, t in moves]
    put.append(_Ins(line, "bl", [donor.name], set(_ARGUMENTS), set(_LOST), "call", to=donor.name, text=f"bl {donor.name}"))
    if into:  # (m2c takes r0 for the next call's argument only where it is set: `mov r0, r0` says so)
        put.append(_Ins(line, kind="pure", reads={"r0"}, writes={into}, text=f"mov {into}, r0"))
    put += [_Ins(line, kind="pure", writes={a}, text=f"ldr {a}, =0x{n:X}") for a, n in again]
    new[place + 1:place + 1] = put
    _drop_dead(new, {**called, donor.name: donor.arguments})
    # a value the copy loaded that something still reads: this was not all of it
    return None if any(ins.kind == "gone" for ins in new) else new


def _written(asm: str, items: list[_Ins]) -> str:
    lines, texts = asm.split("\n"), {}
    # (m2c refuses a listing that calls one register both sb and r9: the listing's own name is used)
    spelled = {name: alias for alias, name in _ALIASES.items() if re.search(rf"\b{alias}\b", asm)}
    for ins in items:
        texts.setdefault(ins.line, []).append(ins)
    out = []
    for number, line in enumerate(lines):
        for ins in texts.get(number, [None]):
            if ins is None:
                out.append(line)
            elif ins.text:
                out.append("\t" + re.sub(r"\br(?:9|1[0-2])\b", lambda m: spelled.get(m[0], m[0]), ins.text))
            elif ins.kind != "dropped":
                out.append(line)
            elif ins.label:
                out.append(f"{ins.label}:")
    return "\n".join(out)


class Finder:
    """The matched functions of a game, each read once."""

    def __init__(self):
        self.sources: dict[tuple, _Source] = {}

    def source(self, donor: Donor) -> _Source:
        if donor not in self.sources:
            self.sources[donor] = _Source(donor)
        return self.sources[donor]

    def with_calls(self, asm: str, donors) -> tuple[str, dict[str, int]]:
        """(`asm` with each inlined copy of a donor as a call of it, {donor's name: its copies})."""
        items, pool = _read(asm)
        words, counts, called = set(pool.values()), {}, {}
        ready = [s for d in donors if (s := self.source(d)).usable and s.numbers <= words and not re.search(rf"\b{re.escape(d.name)}\b", asm)]
        target = _Target(items, pool) if ready else None
        for source in sorted(ready, key=lambda s: (-len(s.effects), s.donor.name)):  # (the largest first: it may hold another)
            for _ in range(REPEATS):
                new = _replace_one(target, source, called)
                if new is None:
                    break
                items, target = new, _Target(new, pool)
                called[source.donor.name] = source.donor.arguments
                counts[source.donor.name] = counts.get(source.donor.name, 0) + 1
        return (_written(asm, items), counts) if counts else (asm, {})
