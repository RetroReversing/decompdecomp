"""Functions luvdis and its candidate rounds left out of the split, or cut short, read from the bytes between them.

An audit of eleven imported games found 3-68% more code than the split listed. The candidate check
(candidates.plausible_function) reads straight ahead, so a function with a literal pool or a switch table in its middle,
or longer than 2 KiB, was "no function" even where listed code calls it; a function after another's literal pool sits
after neither a return nor padding, so it was never tried; and a 32 MiB cartridge ran out of its half hour with hundreds
of good candidates untried. luvdis only reads Thumb, so ARM functions that save nothing were never looked for at all.

This pass follows each function's branches instead (arch/arm_flow, through discover.extent) and runs no luvdis, so it
takes seconds. A start needs evidence, and then has to read as one whole function that fits between its neighbours:

- the cartridge's entry point, a `bl` from known code, or the address of code in a literal pool known code loads;
- a word in a table outside any function, when the code it names opens and closes a stack frame;
- its place: right after a known function, or a frame that is opened and closed the same way in a gap between known
  functions. The code of a game is one or a few stretches, so graphics and sound further away are never searched.

Every function found is read for more calls and pointers, until nothing new turns up.
"""
from __future__ import annotations

import bisect
import heapq
import re

from ...arch import arm_flow
from . import sdk_library
from .discover import MAX_BYTES, _end, _word, extent

BASE = 0x08000000
CODE = BASE + 0xC0  # the header is before it
# The longest stretch between two known functions that is searched for more. A larger one is data.
MAX_GAP = 0x10000
# How far past the last function before such a stretch (or the end of the code) the search goes on.
TAIL = 0x1000
SHARED_TAIL = 32  # the shortest listed start inside a function that is kept because other code calls it
MAX_COMPUTED = 0x800  # the longest routine whose jumps can't be read
MAX_OWN_DATA = 0x40  # the most words behind an ARM routine that it takes the address of
PASSES = 20  # how often an import repeats the search, at most (most games settle in two; six pieces of one function took six)
PADDING = 16  # a longer run of zeros than alignment needs ends "right after"
_BX_PC = b"\x78\x47"
_EMPTY = b"\x70\x47"  # bx lr alone: an empty function
_LDR_IP_BX_IP = bytes.fromhex("00c09fe51cff2fe1")


def stub(rom: bytes, address: int, thumb: bool) -> int | None:
    """The size of a linker's or libgcc's stub at `address`, which jumps and never returns: `_call_via_rN` (`bx rN;
    nop`), Thumb to ARM (`bx pc; nop`, then an ARM `b`), ARM to anywhere (`ldr ip, [pc]; bx ip` and the address)."""
    off = address - BASE
    if not thumb:
        return 12 if address % 4 == 0 and rom[off:off + 8] == _LDR_IP_BX_IP else None
    half = int.from_bytes(rom[off:off + 2], "little")
    if half & 0xFF87 != 0x4700 or half == 0x4770 or rom[off + 2:off + 4] not in (b"\xc0\x46", b"\0\0"):
        return None
    if half != 0x4778:
        return 4
    return 8 if address % 4 == 0 and rom[off + 7:off + 8] == b"\xea" else None


def _switches(flow: arm_flow.Flow, jump: arm_flow.Ins) -> int | None:
    """Where a `bx rN` goes when the code before it made the address from its own place, to go on in the other mode
    right behind itself: `adr r3, #0; bx r3` into ARM code, `add r3, pc, #4; add r3, r3, #1; bx r3` back."""
    size, at, more = 2 if flow.thumb else 4, jump.address, 0
    for _ in range(2):
        at -= size
        code = flow.code[at - flow.start:at - flow.start + size] if at in flow.reached else b""
        half = int.from_bytes(code, "little")
        n = int(jump.operands[1:]) if re.fullmatch(r"r\d+", jump.operands) else -1
        if not code or n < 0:
            return None
        if flow.thumb:
            if half & 0xF800 == 0xA000 and half >> 8 & 7 == n:  # adr
                return ((at + 4) & ~3) + (half & 0xFF) * 4 + more & ~1
            if half & 0xFF00 != 0x3000 | n << 8:  # adds rN, #imm
                return None
            more += half & 0xFF
        else:
            if half & 0xFFFFFF00 == 0xE28F0000 | n << 12:  # add rN, pc, #imm
                return at + 8 + (half & 0xFF) + more & ~1
            if half & 0xFFFFFF00 != 0xE2800000 | n << 16 | n << 12:
                return None
            more += half & 0xFF
    return None


def _comes_back(rom: bytes, address: int) -> bool:
    """Whether the ARM code a Thumb function goes on in ends by going back to Thumb code behind it: then it is the
    middle of that function (a sound mixer's inner loop). One that returns by itself is listed: a public decompilation
    has three of those as functions, each behind a Thumb one that only saves the registers."""
    flow = arm_flow.read(rom[address - BASE:address - BASE + MAX_COMPUTED], address, False)
    return any(ins.mnemonic == "bx" and _switches(flow, ins) is not None for ins in flow.reached.values())


def _reads_as_arm(flow: arm_flow.Flow) -> bool:
    """Whether what was read is like ARM code: nearly any word is an ARM instruction, most of them conditional ones or
    ones nothing runs. Code opens with one that always runs, and so are most of the rest."""
    always = 0
    for ins in flow.reached.values():
        word = flow.word(ins.address)
        if not word or word & 0x0E000000 == 0x08000000 and ((word >> 16) & 0xF == 15 or not word & 0xFFFF):
            return False  # zero, or a load or store of several registers at pc, or of none
        always += word >> 28 == 0xE
    return flow.word(flow.start) >> 28 == 0xE and 2 * always > len(flow.reached)


def computed_end(rom: bytes, start: int, limit: int) -> int | None:
    """The end of hand-written ARM code at `start` that jumps to an address it works out (a sound mixer unrolled, one
    entry per sample): where it goes can't be read, but it is all one function when it runs from `start` to the next
    one at `limit` and its last word leaves it."""
    flow = arm_flow.read(rom[start - BASE:limit - BASE], start, False)
    if not flow.unresolved or len(flow.reached) < 8 or start not in flow.reached or not _reads_as_arm(flow):
        return None
    end = limit
    while end > start and _word(rom, end - 4 - BASE) in (0, 0xE1A00000):
        end -= 4
    if end - start < 8:
        return None
    last = _word(rom, end - 4 - BASE)
    leaves = last >> 24 == 0xEA or last & 0xFFFFFFF0 == 0xE12FFF10 or last & 0xFE108000 == 0xE8108000
    return end if leaves else None


def arm_data_end(rom: bytes, start: int, end: int, limit: int) -> int:
    """Where the ARM function `start`-`end` ends with the words behind its last instruction that it takes the address
    of (`add r0, pc, #n`: a size table, a mixer's own variables): up to the next function at `limit`, when near."""
    if not 0 < limit - end <= MAX_OWN_DATA:
        return end
    for at in range(start, end, 4):
        word = _word(rom, at - BASE)
        if word & 0x0FEF0000 in (0x028F0000, 0x024F0000):  # add/sub rX, pc, #imm
            turn = (word >> 8 & 0xF) * 2
            value = (word & 0xFF) >> turn | (word & 0xFF) << 32 - turn & 0xFFFFFFFF
            if end <= at + 8 + (value if word & 0x00800000 else -value) < limit:
                return limit
    return end


def epilogue_end(rom: bytes, flow: arm_flow.Flow, end: int, limit: int) -> int:
    """Where the Thumb function `flow`, whose code never returns, ends with the epilogue its compiler still wrote behind
    a loop without an end (GCC -O0): the one that undoes its own frame, right behind its last pool word at `end`."""
    first = flow.reached.get(flow.start)
    if not flow.thumb or first is None or first.mnemonic != "push" or "lr" not in first.operands or flow.unresolved \
            or any(ins.returns or ins.mnemonic == "bx" for ins in flow.reached.values()):
        return end
    room = flow.reached.get(first.address + 2)
    room = int(room.operands[5:], 0) if room and room.mnemonic == "sub" and room.operands.startswith("sp, #") else 0
    saved = int.from_bytes(flow.code[:1], "little")
    tail = [0xB000 | room // 4] * bool(room) + [0xBC00 | saved] * bool(saved)
    off = end - BASE
    size = 2 * len(tail) + 4
    if end + size > limit or rom[off:off + 2 * len(tail)] != b"".join(half.to_bytes(2, "little") for half in tail):
        return end
    pop, leave = (int.from_bytes(rom[off + size - back:off + size - back + 2], "little") for back in (4, 2))
    return end + size if pop in (0xBC01, 0xBC02, 0xBC08) and leave == 0x4700 | (pop & 0xFF).bit_length() - 1 << 3 else end


_TEXT = re.compile(rb"[\0 -~\xc1-\xff]*")


def _no_code(rom: bytes, address: int, size: int) -> bool:
    """Whether a listed start is plainly data: alignment, the middle of a table of addresses, or text. (One game's
    messages were listed as 36 functions: a zero and a letter read as an instruction.)"""
    code = rom[address - BASE:address - BASE + size]
    if not code.strip(b"\0") or size <= 4 and _table_word(rom, address):
        return True
    opening = rom[address - BASE:address - BASE + 8]
    # (all of it: `ldr r5, [pc, #0x1b4]; add r5, r8; ldr r4, [r5]` is `mMED,h`, and the code after it isn't text)
    return len(opening) == 8 and _TEXT.fullmatch(opening + code) is not None and len(re.findall(rb"[A-Za-z #]", opening)) >= 6 \
        and b"G" not in opening[1::2] and opening[1::2].count(b"F") < 2
    # (`bx rN` ends in the first letter: `_call_via_rN` reads as text; `mov r0, r8` in the second, and a function that
    # saves the high registers opens with several)


def _in_text(rom: bytes, address: int) -> bool:
    """Whether an address lies in text: nothing around it is anything else, and most of it is letters. A few letters
    read as an instruction, so the menus of a game in six languages held a dozen "functions" of 4 to 250 bytes. (Of
    4,479 matched functions in twelve games none comes near: at most 45% letters, and 94% characters at all.)"""
    around = rom[max(address - BASE - 32, 0):address - BASE + 32]
    return len(around) == 64 and len(re.findall(rb"[A-Za-z ]", around)) >= 32 \
        and len(re.findall(rb"[\0\n\r -~\xc1-\xff]", around)) >= 62


def _table_word(rom: bytes, address: int) -> bool:
    """Whether a listed start is in the middle of a table of ROM addresses: the upper half of one word and the lower
    half of the next, when that address ends in 0xBDxx, read as an instruction and a return."""
    off = address - BASE
    return address % 4 == 2 and 2 <= off <= len(rom) - 6 and all(
        BASE <= _word(rom, at) < BASE + len(rom) for at in (off - 2, off + 2))


def _framed(flow: arm_flow.Flow, size: int) -> bool:
    """Whether the Thumb function opens with `push {.., lr}` and pops the same low registers: what a compiler writes,
    and data that happens to decode rarely does."""
    first = flow.reached.get(flow.start)
    if size < 8 or first is None or first.mnemonic != "push" or "lr" not in first.operands:
        return False
    low = set(re.findall(r"r[4-7]", first.operands))
    pops = [set(re.findall(r"r[4-7]", ins.operands)) for ins in flow.reached.values() if ins.mnemonic == "pop"]
    return bool(pops) and (not low or low in pops)


def _entry(rom: bytes) -> int | None:
    """Where the branch at the cartridge's first word goes."""
    ins = arm_flow.decode(rom[:4], BASE, BASE, False)
    return ins.target if ins and ins.target and CODE <= ins.target < BASE + len(rom) else None


AFTER = "it follows a known function"


class _Search:
    def __init__(self, rom: bytes, functions: list[tuple[int, int, bool]], flows: dict, check=lambda: None,
                 rejected: set[int] = frozenset()):
        self.check = check  # called now and then: Stop
        self.rejected = rejected  # starts a search before this one proved to be none: split_up doesn't list them again
        self.rom, self.top, self.flows = rom, BASE + len(rom), flows
        self.spans = {address: (address + size, thumb) for address, size, thumb in functions if size > 0}
        self.starts = sorted(self.spans)
        self.why: dict[int, str] = {}
        self.called: list[int] = []  # sorted
        self.inner: set[int] = set()  # where known code jumps: the middle of a function, never a new one's start
        self.middles: set[int] = set()  # ... in the other mode: ARM code inside a Thumb function, or its Thumb rest
        self.pool: set[int] = set()
        self.evidence: dict[tuple[int, bool], str] = {}
        self.sure: set[tuple[int, bool]] = set()  # called, or the entry point
        for address in self.starts:
            self.learn(address)

    def flow(self, address: int, size: int, thumb: bool) -> arm_flow.Flow:
        key = (address, size, thumb)
        if key not in self.flows:
            code = self.rom[address - BASE:address - BASE + size]
            self.flows[key] = arm_flow.read(code, address, thumb, image=self.rom, base=BASE)
        return self.flows[key]

    def limit(self, address: int) -> int:
        """Where the next known function starts."""
        k = bisect.bisect_right(self.starts, address)
        return self.starts[k] if k < len(self.starts) else self.top

    def owned(self, address: int) -> bool:
        k = bisect.bisect_right(self.starts, address) - 1
        return k >= 0 and address < self.spans[self.starts[k]][0]

    def learn(self, address: int) -> None:
        """What a known function's code says about others."""
        self.check()
        end, thumb = self.spans[address]
        flow = self.flow(address, end - address, thumb)
        for ins in flow.reached.values():
            if ins.mnemonic == "bx" and (other := _switches(flow, ins)) is not None \
                    and (not thumb or _comes_back(self.rom, other)):
                self.inner.add(other)
                self.middles.add(other)
            if ins.target is not None and CODE <= ins.target < self.top:
                if not ins.call:
                    self.inner.add(ins.target)
                    if stub(self.rom, ins.target, thumb):  # (a branch to a stub leaves the function)
                        self.evidence.setdefault((ins.target, thumb), "known code jumps to it")
                elif ins.target not in self.spans:
                    k = bisect.bisect_left(self.called, ins.target)
                    if k == len(self.called) or self.called[k] != ins.target:
                        self.called.insert(k, ins.target)
                    self.evidence[ins.target, thumb] = "known code calls it"
                    self.sure.add((ins.target, thumb))
            if ins.call and ins.target is None and (key := self._called_register(flow, ins)) is not None \
                    and key[0] not in self.spans:
                k = bisect.bisect_left(self.called, key[0])
                if k == len(self.called) or self.called[k] != key[0]:
                    self.called.insert(k, key[0])
                self.evidence[key] = "known code calls it"
                self.sure.add(key)
            if ins.literal is not None and BASE <= ins.literal <= self.top - 4:
                self.pool.add(ins.literal)
                value = _word(self.rom, ins.literal - BASE)
                # (compiled code is 4-aligned; an even address is ARM code or, mostly, data)
                if value & 2 or not CODE <= value & ~1 < self.top - 8:
                    continue
                if value & 1 or _word(self.rom, value - BASE) >> 28 == 0xE:
                    key = value & ~1, bool(value & 1)
                    if self.evidence.get(key, "the table").startswith("the table"):  # (which proves less)
                        self.evidence[key] = "known code loads its address"

    def _called_register(self, flow: arm_flow.Flow, call: arm_flow.Ins) -> tuple[int, bool] | None:
        """(address, is Thumb) of what a `bx rN` call goes to, when the code right before it loaded rN with it. The
        start code calls a game's main so, and main never returns: only being called says it is a function."""
        register, size = call.operands, 2 if flow.thumb else 4
        for back in range(1, 5):
            ins = flow.reached.get(call.address - back * size)
            if ins is None or ins.call or ins.ends:
                return None
            if register not in ins.writes:
                continue
            if ins.literal is None or not BASE <= ins.literal <= self.top - 4:
                return None
            value = _word(self.rom, ins.literal - BASE)
            address, thumb = value & ~1, bool(value & 1)
            if not CODE <= address < self.top - 8 or value & 2 and not thumb \
                    or not thumb and _word(self.rom, address - BASE) >> 28 != 0xE:
                return None
            return address, thumb
        return None

    def tables(self) -> None:
        """Words outside any function that name code with a frame."""
        for found in re.finditer(rb"[\x08\x09]", self.rom):
            off = found.start() - 3
            if off < 0 or off % 4 or self.rom[off] & 3 != 1:
                continue
            target = _word(self.rom, off) - 1
            if CODE <= target < self.top - 8 and self.rom[target - BASE + 1] == 0xB5 and not self.owned(BASE + off):
                self.evidence.setdefault((target, True), f"the table word at 0x{BASE + off:08X} holds its address")

    def add(self, address: int, thumb: bool, reason: str, framed: bool = False) -> int:
        """The function's size once it is listed, or 0 when what is there isn't one that fits."""
        if address % (2 if thumb else 4) or self.owned(address) or address in self.middles and (address, thumb) not in self.sure \
                or any(address - back in self.pool for back in range(4)):
            return 0
        sure, limit = (address, thumb) in self.sure, self.limit(address)
        if not sure and _in_text(self.rom, address):
            return 0  # (a word that names it is a pointer to text)
        size = stub(self.rom, address, thumb)
        if size is None:
            # a frame opened right after another function is one, whether or not it returns
            opens = not framed and reason == AFTER and thumb and self.rom[address - BASE + 1] == 0xB5
            size = extent(self.rom, address, thumb, limit, sure or opens, self.owned, shared=sure)
            if size is None and not thumb:
                size = self._arm(address, limit, sure or reason != AFTER)
            if size is None and thumb and (sure or reason == "known code loads its address"):
                size = self._stops(address, limit)
            empty = reason == AFTER and thumb and address % 4 == 0 and self.rom[address - BASE:address - BASE + 2] == _EMPTY
            if size is None or not sure and size < (2 if empty else 4 if thumb else 8):
                return 0
            if not thumb and not sure and _word(self.rom, address - BASE) >> 28 != 0xE:
                return 0  # small numbers in a table read as instructions that hardly ever run (`..eq`)
            flow = self.flow(address, size, thumb)
            if framed and not _framed(flow, size):
                return 0
            for other in () if not thumb else self.called[bisect.bisect_right(self.called, address):
                                     bisect.bisect_left(self.called, address + size)]:
                # another function starts in there, unless this one's own code runs through it
                if other not in flow.pool and (other not in flow.reached or thumb and
                                               self.rom[other - BASE + 1] == 0xB5):
                    return 0
        elif address + size > limit:
            return 0
        bisect.insort(self.starts, address)
        self.spans[address], self.why[address] = (address + size, thumb), reason
        self.learn(address)
        return size

    def _arm(self, address: int, limit: int, named: bool) -> int | None:
        """ARM code that is hand-written: it takes its arguments in any register (told from data by its length where
        nothing names it), or jumps to an address it works out."""
        size = extent(self.rom, address, False, limit, True, self.owned)
        if size is not None:
            note = arm_flow.entry_note(self.flow(address, size, False)) or ""
            if note and not note.startswith("Uses ") or not named and size < 32:
                return None
            return size
        if named:  # (where other code names a function, this one ends: two mixers stood behind the first one's jumps)
            inside = min((a for a, thumb in self.evidence if not thumb and address < a < limit), default=limit)
            for stop in (inside, limit):
                if stop - address <= MAX_COMPUTED and (end := computed_end(self.rom, address, stop)) is not None:
                    return end - address
        return None

    def _stops(self, address: int, limit: int) -> int | None:
        """The size of Thumb code that ends in a call that never returns, with the pool of the code before it right
        behind: a cartridge's start code goes on in Thumb, calls main and exit, and both parts load the same pool."""
        off = address - BASE
        flow = arm_flow.read(self.rom[off:limit - BASE], address, True, image=self.rom, base=BASE)
        for call in sorted((ins for ins in flow.reached.values() if ins.call), key=lambda ins: ins.address):
            after = call.address + call.size
            at = after + after % 4
            if at not in self.pool or after % 4 and any(self.rom[after - BASE:at - BASE]):
                continue
            code = arm_flow.read(self.rom[off:after - BASE], address, True, image=self.rom, base=BASE)
            if code.unresolved or any(
                    not ins.ends and ins is not code.reached.get(call.address) and ins.address + ins.size not in code.reached
                    or ins.target is not None and not ins.call and ins.target not in code.reached
                    for ins in code.reached.values()):
                return None
            words = self.pool | {ins.literal for ins in code.reached.values() if ins.literal is not None}
            while at in words and at + 4 <= limit:
                at += 4
            self.flows[address, at - address, True] = code  # (the words behind it aren't code)
            return at - address
        return None

    def false_starts(self) -> set[int]:
        """Listed starts nothing calls that lie in the literal pool, the switch table or the middle of the function
        before them, which reads as whole only without them: a pool word that looked like a prologue, a switch's case.
        They kept that function from being listed, or cut it short."""
        out: set[int] = set()
        heads = [(a, t, False) for a, (_, t) in self.spans.items() if t]
        heads += [(a, t, True) for a, t in self.sure if t and a not in self.spans and not self.owned(a)]
        for end, _ in self.spans.values():  # a frame opened after a known function is one too
            at = end + -end % 4
            if at < self.top - 4 and self.rom[at - BASE + 1] == 0xB5 and at not in self.spans and not self.owned(at):
                heads.append((at, True, True))
        heapq.heapify(heads)
        while heads:
            address, thumb, missing = heapq.heappop(heads)
            if address in out or stub(self.rom, address, thumb):
                continue
            k = bisect.bisect_right(self.starts, address)
            following = [a for a in self.starts[k:k + 32] if a not in out]
            if not following or self.is_called(following[0]) or not missing and not self._leaves(address, following[0]):
                continue
            if extent(self.rom, address, thumb, following[0], called=True) is not None:
                continue
            following.append(self.limit(following[-1]))
            for count in range(1, len(following)):
                if self.is_called(following[count - 1]):
                    break
                size = extent(self.rom, address, thumb, following[count], called=True, known=self.owned, shared=True)
                if size is None:
                    continue
                flow = self.flow(address, size, thumb)
                inside = [a for a in following[:count] if a < address + size]
                if all(a & ~3 in flow.pool or a in flow.reached and self.rom[a - BASE + 1] != 0xB5 for a in inside):
                    out.update(inside)
                    at = address + size + -(address + size) % 4
                    if inside and at < self.top - 4 and self.rom[at - BASE + 1] == 0xB5 and at not in self.spans:
                        heapq.heappush(heads, (at, True, True))  # (every start of a file was two bytes early)
                break
        return out

    def halves(self) -> dict[int, int]:
        """{address: whole size} of the listed functions that go on in ones listed behind them, which are no functions.
        A Thumb `b` reaches 2 KiB, so a function of many writes its long jumps as `bl`, and one that goes into its far
        half reads as a call: that half is then listed, and what each half jumps to in the other is a call too. The
        half behind opens no frame of its own and jumps back into the middle of the first, and nothing else calls it.
        (One function of 9 KiB was listed as two, with 210 bytes between them in neither.)"""
        out: dict[int, int] = {}
        for address in list(self.starts):
            if address not in self.spans:
                continue
            end, thumb = self.spans[address]
            if not thumb or self.rom[address - BASE + 1] != 0xB5:
                continue
            k = bisect.bisect_right(self.starts, address)
            following = self.starts[k:k + 8]
            whole = None
            for count, start in enumerate(following):
                stop, mode = self.spans[start]
                if not mode or self.rom[start - BASE + 1] == 0xB5 or stop - address > MAX_BYTES or start - end > MAX_GAP:
                    break
                if not any(ins.call and ins.target is not None and address < ins.target < start
                           for ins in self.flow(start, stop - start, mode).reached.values()):
                    continue  # (it makes no `bl` into the middle of what is before it)
                limit = self.limit(start)
                size = extent(self.rom, address, True, limit, called=True, known=self.owned, shared=True)
                if size is None or address + size <= start:
                    continue
                flow = self.flow(address, size, True)
                pieces = following[:count + 1]
                if all(a in flow.reached for a in pieces) \
                        and any(ins.target in pieces for ins in flow.reached.values()) \
                        and not self._called_from_outside(pieces, address, address + size):
                    whole = size, pieces
            if whole:
                size, pieces = whole
                for start in pieces:
                    self.starts.remove(start)
                    del self.spans[start]
                self.spans[address] = (address + size, True)
                self.learn(address)
                out[address] = size
        return out

    def _called_from_outside(self, starts: list[int], low: int, high: int) -> bool:
        """Whether a function outside `low`-`high` calls one of `starts`."""
        return any(ins.call and ins.target in starts for address, (end, thumb) in self.spans.items()
                   if not low <= address < high for ins in self.flow(address, end - address, thumb).reached.values())

    def blocking(self) -> set[int]:
        """Listed starts nothing names that are a pool word of the function before, when that one is missing: only a
        table names it, so false_starts, which runs before the tables are read, had nothing to read there."""
        out = set()
        for address, thumb in self.evidence:
            start = self.limit(address)
            if not thumb or self.owned(address) or start == self.top or start in self.why \
                    or any((start, mode) in self.evidence for mode in (True, False)):
                continue
            size = extent(self.rom, address, True, self.limit(start), called=True, known=self.owned)
            end = address + (size or 0)
            if end > start and self.rom[end - BASE + 1:end - BASE + 2] == b"\xb5" and not end % 4:
                flow = self.flow(address, size, True)
                if start & ~3 in flow.pool and _framed(flow, size):
                    out.add(start)
        out |= self.constants()
        return out - self.entered(out)

    def constants(self) -> set[int]:
        """Listed starts nothing names that are, whole, words loaded by an unlisted function right after a known one. A
        function of four instructions that only a table named had its one constant listed as a "function" of two behind
        it: it saves nothing, so the table word proved nothing, and with that start in the way it never read as whole."""
        out = set()
        for before in self.starts:
            end, thumb = self.spans[before]
            address = end + -end % 4
            if not thumb or address >= self.top or self.rom[end - BASE:address - BASE] not in (b"", b"\0\0", b"\xc0\x46"):
                continue
            start = self.limit(address)
            if self.owned(address) or start == self.top or start - address > MAX_BYTES or start in self.why \
                    or address in self.pool or address in self.inner or self.is_called(start) \
                    or any((start, mode) in self.evidence for mode in (True, False)):
                continue
            size, whole = extent(self.rom, address, True, self.limit(start)), self.spans[start][0]
            if size and address + size >= whole and self.flow(address, size, True).pool.issuperset(range(start & ~3, whole, 4)):
                out.add(start)
        return out

    def is_called(self, address: int) -> bool:
        k = bisect.bisect_left(self.called, address)
        return k < len(self.called) and self.called[k] == address

    def entered(self, starts: set[int]) -> frozenset[int]:
        """Those of `starts` that another function calls (one's own far `bl` to its end is a jump, once it is whole)."""
        return frozenset(ins.target for address, (end, thumb) in self.spans.items() if starts
                         for ins in self.flow(address, end - address, thumb).reached.values()
                         if ins.call and ins.target in starts and not address <= ins.target < end)

    def _leaves(self, address: int, following: int) -> bool:
        """Whether a listed function's code goes to, or loads from, the bytes from the next one on."""
        end, thumb = self.spans[address]
        flow = self.flow(address, end - address, thumb)
        return flow.unresolved or any(
            ins.target is not None and not ins.call and following <= ins.target < following + 0x2000
            or ins.literal is not None and ins.literal > following - 4 for ins in flow.reached.values())

    def grow(self) -> dict[int, int]:
        """The listed functions that stop before code they branch to, with their whole size: an epilogue after a literal
        pool, left out when the function was read straight ahead. Or halfway through a `bl`: a halfword elsewhere that
        reads as a literal load made the straight reading skip half an instruction of a function that is only calls,
        and it ended out of step, before the function's last call and its return."""
        out = {}
        for address in self.starts:
            end, thumb = self.spans[address]
            limit = self.limit(address)
            if end >= limit:
                continue
            size = stub(self.rom, address, thumb)
            if size is None:
                flow = self.flow(address, end - address, thumb)
                if not flow.unresolved and not any(
                        ins.target is not None and not ins.call and end <= ins.target < limit
                        or ins.literal is not None and end - 4 < ins.literal < limit
                        or not ins.ends and (at := ins.address + ins.size) not in flow.reached and end - 2 * thumb <= at <= end
                        for ins in flow.reached.values()):
                    continue
                size = extent(self.rom, address, thumb, limit, called=True, known=self.owned, shared=True)
            if size and end < address + size <= limit:
                if address not in self.why:  # (a piece split_up just listed: its size is read from `spans`)
                    out[address] = size
                self.spans[address] = (address + size, thumb)
                self.learn(address)
        return out

    def split_up(self) -> dict[int, int]:
        """{address: size} of the listed functions that end before their listed end, where whole functions fill the
        rest: luvdis lists hand-written code, which may save nothing and share its constants, as one long function."""
        out = {}
        for address in list(self.starts):
            end, thumb = self.spans[address]
            if _end(self.flow(address, end - address, thumb)) >= end - 2 and not (
                    thumb and end % 4 == 2 and end - address > 2 and self.rom[end - 2 - BASE:end - BASE] == _EMPTY):
                continue  # (read already: most functions are whole)
            size = stub(self.rom, address, thumb) or self._whole(address, thumb, end)
            if not size or address + size >= end:
                continue
            pool = {i.literal for i in self.flow(address, size, thumb).reached.values() if i.literal is not None}
            at, pieces = address + size, []
            while at < end:
                off = at - BASE
                if at % 4 == 0 and (at in pool or at in self.pool):
                    at += 4
                    continue
                if self.rom[off:off + 2] in (b"\0\0", b"\xc0\x46"):
                    at += 2
                    continue
                for mode in (thumb, not thumb) if at not in self.rejected else ():
                    size_of = stub(self.rom, at, mode) or self._whole(at, mode, end) or self._fills(address, at, mode)
                    if size_of and (mode or _reads_as_arm(self.flow(at, size_of, mode))) and self._opens(at, size_of, mode):
                        break
                else:
                    break
                pieces.append((at, size_of, mode))
                pool |= {i.literal for i in self.flow(at, size_of, mode).reached.values() if i.literal is not None}
                at += size_of
            at += -at % 4
            if at < end and at not in self.rejected and (off := at - BASE) and self.rom[off + 1] == 0xB5:
                pieces = pieces if pieces and at > pieces[-1][0] else []  # (a frame: found by its place, maybe past `end`)
            elif not pieces or at < end and not all(mode and _framed(self.flow(a, s, mode), s) for a, s, mode in pieces):
                continue  # (bytes nothing explains after functions with a frame each are in none of them)
            out[address] = size
            self.spans[address] = (address + size, thumb)
            for at, size, mode in pieces:
                bisect.insort(self.starts, at)
                self.spans[at], self.why[at] = (at + size, mode), "the listed function before it ends there"
            for at in (address, *(at for at, *_ in pieces)):
                self.learn(at)
        return out

    def _fills(self, address: int, at: int, thumb: bool) -> int | None:
        """The size of the Thumb function at `at` when it ends past the listed end of `address`, right before the next
        known one: a word of the first's pool that reads as a literal load ended the listing two instructions into it."""
        limit = self.limit(address)
        size = self._whole(at, True, limit) if thumb and at % 4 == 0 else None
        return size if size and 0 <= limit - at - size < 4 else None

    def _whole(self, address: int, thumb: bool, end: int) -> int | None:
        return None if address % (2 if thumb else 4) else \
            extent(self.rom, address, thumb, end, called=True, known=self.owned, shared=True)

    def _opens(self, address: int, size: int, thumb: bool) -> bool:
        """Whether code nothing calls is a function and not the rest of the one before it."""
        flow = self.flow(address, size, thumb)
        note = arm_flow.entry_note(flow) or ""  # (hand-written code takes its arguments in any register)
        # (a jump through a register that belongs to the caller, which nothing here sets: a sine table ended in `bx sb`)
        kept = {"r4", "r5", "r6", "r7", "r8", "sb", "sl", "fp"} if size > 4 else set()  # (`bx r4; nop` is libgcc's stub)
        written = {register for ins in flow.reached.values() for register in ins.writes}
        return (address, thumb) in self.sure or address not in self.inner and (not note or note.startswith("Uses ")) \
            and any(ins.returns or ins.mnemonic == "bx" and (ins.operands not in kept or ins.operands in written)
                    for ins in flow.reached.values())

    def follow(self) -> None:
        """List what the evidence names until it names nothing new."""
        tried: dict[tuple[int, bool], int] = {}
        while new := [key for key in sorted(self.evidence) if tried.get(key) != len(self.spans)]:
            count = len(self.spans)
            for key in new:
                reason = self.evidence[key]
                self.add(*key, reason, framed=reason.startswith("the table"))
                tried[key] = count
            if len(self.spans) == count:
                return

    def gaps(self) -> None:
        """List what stands between the known functions."""
        for start in list(self.starts):
            at, thumb = self.spans[start]
            limit, after, end, front = self.limit(start), True, at, start
            if limit == self.top or limit - at > MAX_GAP:
                limit = min(limit, at + TAIL)
            while at < limit - 3:
                off = at - BASE
                if at % 4:  # (a function after another is aligned, past a zero or a nop; hand-written ones may not be)
                    if after and thumb and at == end and self.rom[off + 1] == 0xB5 and at not in self.inner and (size := self.add(at, True, AFTER)):
                        front, at = at, at + size
                        end = at
                        continue
                    after = after and self.rom[off:off + 2] in (b"\0\0", b"\xc0\x46")
                    at += 2
                    continue
                if at in self.pool:  # a word known code loads, wherever that is: the function before goes on up to it
                    after = after or any(ins.literal == at for ins in self.flow(
                        front, self.spans[front][0] - front, self.spans[front][1]).reached.values())
                    at += 4
                    end = at if after else end
                    continue
                if _word(self.rom, off) in (0, 0x46C046C0, 0xE1A00000):
                    at += 4
                    continue
                size = 0
                if after and at - end <= PADDING and at not in self.inner:
                    size = self.add(at, thumb, AFTER) \
                        or _word(self.rom, off) >> 28 == 0xE and self.add(at, not thumb, AFTER)
                if not size and self.rom[off + 1] == 0xB5:
                    size = self.add(at, True, "a whole function between known ones", framed=True)
                after = bool(size)
                front, thumb = (at, self.spans[at][1]) if size else (front, thumb)
                at += size or 4
                end = at if size else end


def entry_at(rom: bytes, start: int, limit: int) -> tuple[int, bool] | None:
    """(end, is Thumb) of the function at an address somebody names, never past `limit`; None when neither mode reads
    as a whole one there."""
    for thumb in (False, True):  # (Thumb code hardly ever reads as ARM; a word of ARM is often two of Thumb)
        if start % (2 if thumb else 4):
            continue
        if (size := stub(rom, start, thumb)) and start + size <= limit:
            return start + size, thumb
        if not thumb:
            flow = arm_flow.read(rom[start - BASE:min(limit - BASE, start - BASE + 0x8000)], start, False)
            if not _reads_as_arm(flow):
                continue
        size = extent(rom, start, thumb, limit, called=True, known=lambda _: True, shared=True)
        if size is not None:
            if thumb:
                flow = arm_flow.read(rom[start - BASE:start + size - BASE], start, True, image=rom, base=BASE)
                return epilogue_end(rom, flow, start + size, limit), True
            return arm_data_end(rom, start, start + size, limit), False
        if not thumb and (end := computed_end(rom, start, limit)) is not None:
            return end, False
    return None


def unlisted(rom: bytes, listed: list[tuple[int, int, bool]], check=lambda: None) -> dict:
    """What `complete` says of a project that exists, (start, end, thumb) its functions, in the shape of
    Console.unlisted_functions."""
    sizes = {start: end - start for start, end, _ in listed}
    false, grown, added = complete(rom, [(start, end - start, thumb) for start, end, thumb in sorted(listed)], check)
    real = sorted(sizes.keys() - false)

    def is_data(start: int) -> bool:
        before = bisect.bisect_left(real, start) - 1
        return _no_code(rom, start, sizes[start]) or _in_text(rom, start) or before < 0 or start - real[before] > MAX_GAP

    data = {start for start in false if is_data(start)}
    return {"found": [{"name": f"sub_{start:08X}", "vram": start, "rom": start - BASE, "size": size, "thumb": thumb,
                       "why": why} for start, size, thumb, why in added],
            # (what a listed one leaves out may be the alignment after it only: no boundary to correct)
            "ends": {start: start + size for start, size in grown.items() if size != sizes.get(start) and
                     rom[start + sizes[start] - BASE:start + size - BASE] not in (b"\0\0", b"\xc0\x46")},
            "inside": false - data, "data": data}


def complete(rom: bytes, functions: list[tuple[int, int, bool]], check=lambda: None,
             flows: dict | None = None) -> tuple[set[int], dict[int, int], list[tuple[int, int, bool, str]]]:
    """`_complete`, with the SDK's hand-written functions as long as the SDK's own bytes say (sdk_library.extents)."""
    exact = sdk_library.extents(rom, [(address, size) for address, size, _ in functions], BASE)
    if not exact:
        return _complete(rom, functions, check, flows=flows)
    sizes = {address: size for address, size, _ in functions}
    heads = sorted(exact)

    def inside(address: int) -> bool:
        k = bisect.bisect_left(heads, address) - 1
        return k >= 0 and address < heads[k] + exact[heads[k]]

    false, grown, added = _complete(rom, [(address, exact.get(address, size), thumb) for address, size, thumb in functions
                                          if not inside(address)], check, flows=flows)
    grown = {address: size for address, size in grown.items() if address not in exact and address not in false}
    grown.update({address: size for address, size in exact.items() if size != sizes[address]})
    return (false - exact.keys() | {address for address in sizes if inside(address)}, grown,
            [entry for entry in added if not inside(entry[0])])


def _complete(rom: bytes, functions: list[tuple[int, int, bool]], check=lambda: None,
             keep: frozenset[int] = frozenset(), gone: frozenset[int] = frozenset(),
             flows: dict | None = None) -> tuple[set[int], dict[int, int], list[tuple[int, int, bool, str]]]:
    """What to change in the split's `functions`, (address, size, thumb): the starts that are none, {address: new size}
    of the ones that were cut short or run on over others, and [(address, size, thumb, why)] of the ones it missed.
    `keep`, `gone`: listed starts an earlier round proved to be ones, or none. `flows`: the code read so far."""
    flows = {} if flows is None else flows
    listed = functions
    # (text that code does call is listed again by `follow`)
    data = {address for address, size, thumb in functions if thumb and (_no_code(rom, address, size) or _in_text(rom, address))}
    functions = [f for f in functions if f[0] not in gone]
    functions = [f for f in functions if f[0] not in data]
    search = _Search(rom, functions, flows, check)
    grown = search.split_up()
    for address in keep:
        bisect.insort(search.called, address)
    if false := search.false_starts():
        search = _Search(rom, [f for f in functions if f[0] not in false], flows, check, false)
        grown = search.split_up()
    halves = search.halves()
    false |= {a for a, _, _ in functions if any(h < a < h + size for h, size in halves.items())}
    grown.update(search.grow())
    grown.update(halves)
    if (entry := _entry(rom)) is not None:
        search.evidence[entry, False] = "the cartridge starts there"
        search.sure.add((entry, False))
    search.follow()
    search.tables()
    while True:
        count = len(search.spans)
        search.follow()
        search.gaps()
        if len(search.spans) == count:
            break
    # (a shorter one is a return several functions share, as in the SDK's sound driver: it stays part of the first)
    sizes = {address: size for address, size, _ in listed}
    if entries := search.entered({a for a in false if sizes.get(a, 0) >= SHARED_TAIL}) - keep:
        # code found since calls them: a second way into the function before (hand-written code falls into the next)
        return _complete(rom, listed, check, keep | entries, gone, flows)
    if blocking := search.blocking() - keep:
        return _complete(rom, listed, check, keep, gone | blocking, flows)
    for address in search.starts:  # an ARM routine's own words, or an epilogue nothing reaches, once what follows is known
        end, thumb = search.spans[address]
        limit = search.limit(address)
        whole = epilogue_end(rom, search.flow(address, end - address, True), end, limit) if thumb \
            else arm_data_end(rom, address, end, limit)
        if whole != end:
            search.spans[address] = (whole, thumb)
            if address not in search.why:
                grown[address] = whole - address
    # A start on its own among data, which nothing names and which doesn't read as a function (one was in a table of
    # numbers 3 MiB behind the code)
    around = zip([CODE - MAX_GAP, *search.starts], search.starts, [*search.starts[1:], search.top + MAX_GAP], strict=False)
    lone = {address for before, address, after in around
            if address in sizes and address not in keep and address - before > MAX_GAP and after - address > MAX_GAP
            and extent(rom, address, search.spans[address][1], min(after, search.top), called=True, known=search.owned,
                       shared=True) is None}
    data |= lone - search.entered(lone) - {_word(rom, at - BASE) & ~1 for at in search.pool} if lone else set()
    # (a piece split_up listed may be among the false ones: only the listed ones are to be left out)
    return false & sizes.keys() | data | gone, grown, [(a, search.spans[a][0] - a, search.spans[a][1], search.why[a]) for a in sorted(search.why)]


def settled(rom: bytes, functions: list[tuple[int, int, bool]], check=lambda: None,
            log=lambda _: None) -> tuple[set[int], dict[int, int], list[tuple[int, int, bool, str]]]:
    """`complete`, repeated on its own result until it changes nothing: a function found last can show that a start
    listed before it is none, or where another one ends. (A search of three games right after their import still
    corrected some.) At most PASSES times, so that two readings of the same bytes can't take turns for ever."""
    now = {address: (size, thumb) for address, size, thumb in functions}
    why: dict[int, str] = {}  # the ones a pass added
    flows: dict = {}
    for _ in range(PASSES):
        before = dict(now)
        false, grown, added = complete(rom, [(a, *now[a]) for a in sorted(now)], check, flows=flows)
        for address in false:
            del now[address]
            why.pop(address, None)
        for address, size in grown.items():
            now[address] = size, now[address][1]
        for address, size, thumb, reason in added:
            now[address], why[address] = (size, thumb), reason
        if now == before:
            break
    else:
        log(f"the search for missed functions still changed some after {PASSES} passes and stopped there")
    return ({a for a, *_ in functions if a not in now or a in why},
            {a: now[a][0] for a, size, _ in functions if a in now and a not in why and now[a][0] != size},
            [(a, *now[a], why[a]) for a in sorted(why)])
