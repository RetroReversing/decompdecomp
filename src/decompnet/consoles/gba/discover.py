"""Functions gba-recomp reached that the split doesn't list (recomp.py's `found`; app/recompile_review.py adds them).

gba-recomp's dispatch table holds a block for every address it translated, with its ARM or Thumb mode: its static
traversal of the ROM and its profiling run. A block is not a function (most are branch targets inside one), and its
traversal also takes literal-pool words for code pointers, so it translates data too. An address is offered only with
all of:

- a translated block there, in that mode, outside every listed function and literal pool;
- evidence that it is an entry: a `bl` from a listed function (or from one already accepted), a Thumb function's
  address in a literal pool such code loads, or, in a table outside any function, the address of code that opens by
  saving its return address;
- code that reads as a whole function from there (arch/arm_flow): every path returns or branches within it, nothing
  runs off its end, no boundary note, and no other function's bytes.

A missed function costs a little; a wrong one corrupts the split, so whatever is unsure is left out. Code copied to
IWRAM or EWRAM and run there has no ROM address: it is counted (`ram_blocks`) and never offered.
"""
from __future__ import annotations

import bisect

from ...arch import arm_flow

BASE = 0x08000000
MAX_BYTES = 0x8000  # further than this without returning is not a function read


def ram_blocks(keys: set[int]) -> int:
    """How many of the translated blocks are code in RAM."""
    return sum(1 for key in keys if key >> 24 in (2, 3))


def _word(rom: bytes, off: int) -> int:
    return int.from_bytes(rom[off:off + 4], "little")


def _veneer(flow: arm_flow.Flow, jump: arm_flow.Ins) -> bool:
    """`ldr r4, =function; bx r4`: a far jump the linker or a library writes, which leaves for good."""
    load = flow.reached.get(jump.address - 2)
    return load is not None and load.literal in flow.pool and jump.operands in load.writes


def _end(flow: arm_flow.Flow) -> int:
    """Where the function's bytes end: behind its last instruction, and the pool words there. A word of a pool further
    on, with other code in between, is one it shares with that code."""
    at = max((ins.address + ins.size for ins in flow.reached.values()), default=flow.start)
    for word in sorted(word for word in flow.pool if word >= at):
        if any(flow.code[at - flow.start:word - flow.start]) and flow.code[at - flow.start:word - flow.start] != b"\xc0\x46":
            break
        at = word + 4
    return at


def extent(rom: bytes, address: int, thumb: bool, limit: int, called: bool = False,
           known=lambda _: False, shared: bool = False) -> int | None:
    """How many bytes the function at `address` takes, its literal pool included, ending at or before `limit` (an
    address); None when the code there doesn't prove it is one. `called`: known code calls it, so it is code: it may
    never return (a game's main loop), take its arguments in any register (hand-written ARM) or hold dead code, but
    still has to read as whole. ARM code is hand-written more often than not: a routine shares its constants with its
    neighbours, and may end in a jump into one of them (`known`: whether an address is in a known function).
    `shared`: Thumb code may do that too, and load a word of a pool behind another function (hand-written libraries)."""
    off = address - BASE
    code = rom[off:min(limit - BASE, off + MAX_BYTES)]
    flow = arm_flow.read(code, address, thumb, image=rom, base=BASE)
    if flow.unresolved or address not in flow.reached:
        return None
    leaves = False
    for ins in flow.reached.values():
        if not ins.ends and ins.address + ins.size not in flow.reached:
            return None  # runs on into data, the next function, or a call that may never return
        if ins.target is not None and not ins.call and ins.target not in flow.reached:
            if thumb and not shared or not known(ins.target):
                return None  # leaves for code that isn't part of this: a tail call reads like a cut function
            leaves = True
    if not called and not leaves and not any(ins.returns or ins.mnemonic == "bx" and (not thumb or _veneer(flow, ins))
                                             for ins in flow.reached.values()):
        return None
    end = _end(flow)
    if min(flow.pool, default=address) < address or end > address + len(code):
        return None
    if thumb and not shared and any(ins.literal is not None and address + len(code) - 4 < ins.literal for ins in flow.reached.values()):
        return None
    size = end - address
    if called:
        return size
    if not thumb:
        return size if arm_flow.entry_note(flow) is None and size >= 8 else None
    return None if arm_flow.boundary_facts(code[:size], address, False, thumb, rom, BASE)["notes"] else size


def _refers(rom: bytes, start: int, size: int, thumb: bool) -> tuple[list[tuple[int, int, bool]], set[int]]:
    """What a function's code says about other entries: [(address it calls or names, mode, was it a `bl`)], and the
    literal-pool words it loads (addresses), wherever they are."""
    flow = arm_flow.read(rom[start - BASE:start - BASE + size], start, thumb)
    out, pool = [], set()
    for ins in flow.reached.values():
        if ins.call and ins.target is not None:
            out.append((ins.target, thumb, True))
        if ins.literal is not None and BASE <= ins.literal <= BASE + len(rom) - 4:
            pool.add(ins.literal)
            value = _word(rom, ins.literal - BASE)
            if value & 1:  # an odd ROM address: a Thumb function's (data is loaded even)
                out.append((value & ~1, True, False))
    return out, pool


def discover(rom: bytes, functions: list[dict], keys: set[int]) -> list[dict]:
    """The functions to offer, by address: {"name", "vram", "rom", "size", "thumb", "why"}. `functions`: the split's
    ({"name", "vram", "size", "thumb"}); `keys`: gba-recomp's translated blocks, lowest bit set for Thumb."""
    top = BASE + len(rom)
    listed = sorted((f["vram"], f["vram"] + f["size"]) for f in functions if BASE <= f["vram"] < top and f["size"] > 0)
    starts = [a for a, _ in listed]
    ends = []  # the furthest end of any listed function starting at or before each
    for _, end in listed:
        ends.append(max(end, ends[-1] if ends else 0))
    pool: set[int] = set()

    def taken(address: int) -> bool:
        """Inside a listed function, or one of the words listed code loads."""
        i = bisect.bisect_right(starts, address) - 1
        return (i >= 0 and address < ends[i]) or any(address - back in pool for back in range(4))

    def possible(address: int, thumb: bool) -> bool:
        return (BASE <= address < top and not address % (2 if thumb else 4) and address | int(thumb) in keys
                and not taken(address))

    evidence: dict[tuple[int, bool], str] = {}
    called: set[int] = set()  # starts a `bl` names: no other function runs past one

    def take(source: str, refs: list[tuple[int, int, bool]]) -> None:
        for address, thumb, bl in refs:
            # (a pointer's target is 4-aligned in compiled code; an odd one into data mostly isn't)
            if not possible(address, thumb) or not bl and address % 4:
                continue
            if bl:
                called.add(address)
            evidence.setdefault((address, thumb), f"called from {source}" if bl else f"{source} loads its address")

    reads = []
    for f in functions:
        if BASE <= f["vram"] < top and f["size"] > 0:
            refs, words = _refers(rom, f["vram"], f["size"], f["thumb"])
            pool |= words
            reads.append((f["name"], refs))
    loaded = sorted(pool)  # what the split's own code loads: no offered function may swallow one
    for name, refs in reads:
        take(name, refs)

    covered = bytearray(len(rom))
    for start, end in listed:
        covered[start - BASE:min(end, top) - BASE] = b"\1" * (min(end, top) - start)
    for off in range(0, len(rom) - 3, 4):
        if rom[off + 3] not in (8, 9) or not rom[off] & 1 or covered[off]:
            continue
        address = _word(rom, off) & ~1
        # a table's word could be any number: the code there has to open by saving its return address
        if possible(address, True) and not address % 4 and rom[address - BASE + 1] == 0xB5:
            evidence.setdefault((address, True), f"the table word at 0x{BASE + off:08X} holds its address")

    sizes: dict[tuple[int, bool], int] = {}
    seen_called: set[int] | None = None
    checked: set[tuple[int, bool]] = set()
    while True:
        new = [key for key in evidence if key not in checked]
        if not new and called == seen_called:
            break
        if called != seen_called:  # a new call target bounds what was read past it: read them all again
            seen_called, new, sizes = set(called), list(evidence), {}
        bounds = sorted(set(starts) | called)
        for address, thumb in new:
            checked.add((address, thumb))
            i = bisect.bisect_right(bounds, address)
            if size := extent(rom, address, thumb, bounds[i] if i < len(bounds) else top):
                sizes[address, thumb] = size
                refs, words = _refers(rom, address, size, thumb)
                pool |= words
                take(f"sub_{address:08X}", refs)

    spans = sorted((address, address + size, thumb) for (address, thumb), size in sizes.items() if not taken(address))
    clash: set[int] = set()
    reach, holder = 0, -1
    for i, (address, end, _) in enumerate(spans):  # two readings of the same bytes: neither is certain
        if address < reach:
            clash |= {i, holder}
        if end > reach:
            reach, holder = end, i
    out = []
    for i, (address, end, thumb) in enumerate(spans):
        k = bisect.bisect_right(starts, address)
        w = bisect.bisect_left(loaded, address - 3)
        if i in clash or k < len(starts) and starts[k] < end or w < len(loaded) and loaded[w] < end:
            continue
        out.append({"name": f"sub_{address:08X}", "vram": address, "rom": address - BASE, "size": end - address,
                    "thumb": thumb, "why": evidence[address, thumb]})
    return out
