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
import re

from ...arch import arm_flow
from .discover import _word, extent

BASE = 0x08000000
CODE = BASE + 0xC0  # the header is before it
# The longest stretch between two known functions that is searched for more. A larger one is data.
MAX_GAP = 0x10000
# How far past the last function before such a stretch (or the end of the code) the search goes on.
TAIL = 0x1000
PADDING = 16  # a longer run of zeros than alignment needs ends "right after"
_BX_PC = b"\x78\x47"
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
    def __init__(self, rom: bytes, functions: list[tuple[int, int, bool]], flows: dict):
        self.rom, self.top, self.flows = rom, BASE + len(rom), flows
        self.spans = {address: (address + size, thumb) for address, size, thumb in functions if size > 0}
        self.starts = sorted(self.spans)
        self.why: dict[int, str] = {}
        self.called: list[int] = []  # sorted
        self.inner: set[int] = set()  # where known code jumps: the middle of a function, never a new one's start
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
        end, thumb = self.spans[address]
        for ins in self.flow(address, end - address, thumb).reached.values():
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
            if ins.literal is not None and BASE <= ins.literal <= self.top - 4:
                self.pool.add(ins.literal)
                value = _word(self.rom, ins.literal - BASE)
                # (compiled code is 4-aligned; an even address is ARM code or, mostly, data)
                if value & 2 or not CODE <= value & ~1 < self.top - 8:
                    continue
                if value & 1 or _word(self.rom, value - BASE) >> 28 == 0xE:
                    self.evidence.setdefault((value & ~1, bool(value & 1)), "known code loads its address")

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
        if address % (2 if thumb else 4) or self.owned(address) \
                or any(address - back in self.pool for back in range(4)):
            return 0
        sure, limit = (address, thumb) in self.sure, self.limit(address)
        size = stub(self.rom, address, thumb)
        if size is None:
            # a frame opened right after another function is one, whether or not it returns
            opens = not framed and reason == AFTER and thumb and self.rom[address - BASE + 1] == 0xB5
            size = extent(self.rom, address, thumb, limit, sure or opens, self.owned)
            if size is None or not sure and size < (4 if thumb else 8):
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
        for address, thumb, missing in sorted(heads):
            if address in out or stub(self.rom, address, thumb):
                continue
            k = bisect.bisect_right(self.starts, address)
            following = [a for a in self.starts[k:k + 8] if a not in out]
            if not following or self.is_called(following[0]) or not missing and not self._leaves(address, following[0]):
                continue
            if extent(self.rom, address, thumb, following[0], called=True) is not None:
                continue
            for count in range(1, len(following)):
                if self.is_called(following[count - 1]):
                    break
                size = extent(self.rom, address, thumb, following[count], called=True)
                if size is None:
                    continue
                flow = self.flow(address, size, thumb)
                inside = [a for a in following[:count] if a < address + size]
                if all(a & ~3 in flow.pool or a in flow.reached and self.rom[a - BASE + 1] != 0xB5 for a in inside):
                    out.update(inside)
                break
        return out

    def is_called(self, address: int) -> bool:
        k = bisect.bisect_left(self.called, address)
        return k < len(self.called) and self.called[k] == address

    def _leaves(self, address: int, following: int) -> bool:
        """Whether a listed function's code goes to, or loads from, the bytes from the next one on."""
        end, thumb = self.spans[address]
        flow = self.flow(address, end - address, thumb)
        return flow.unresolved or any(
            ins.target is not None and not ins.call and following <= ins.target < following + 0x2000
            or ins.literal is not None and ins.literal >= following for ins in flow.reached.values())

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
                        or ins.literal is not None and end <= ins.literal < limit
                        or not ins.ends and (at := ins.address + ins.size) not in flow.reached and end - 2 * thumb <= at <= end
                        for ins in flow.reached.values()):
                    continue
                size = extent(self.rom, address, thumb, limit, called=True)
            if size and end < address + size <= limit:
                out[address] = size
                self.spans[address] = (address + size, thumb)
                self.learn(address)
        return out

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
            limit, after, end = self.limit(start), True, at
            if limit == self.top or limit - at > MAX_GAP:
                limit = min(limit, at + TAIL)
            while at < limit - 3:
                off = at - BASE
                if at % 4:  # (a function after another is aligned, past a zero or a nop)
                    after = after and self.rom[off:off + 2] in (b"\0\0", b"\xc0\x46")
                    at += 2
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
                thumb = self.spans[at][1] if size else thumb
                at += size or 4
                end = at if size else end


def complete(rom: bytes, functions: list[tuple[int, int, bool]]
             ) -> tuple[set[int], dict[int, int], list[tuple[int, int, bool, str]]]:
    """What to change in the split's `functions`, (address, size, thumb): the starts that are none, {address: new size}
    of the ones that were cut short, and [(address, size, thumb, why)] of the ones it missed."""
    flows: dict = {}
    search = _Search(rom, functions, flows)
    if false := search.false_starts():
        search = _Search(rom, [f for f in functions if f[0] not in false], flows)
    grown = search.grow()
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
    return false, grown, [(a, search.spans[a][0] - a, search.spans[a][1], search.why[a]) for a in sorted(search.why)]
