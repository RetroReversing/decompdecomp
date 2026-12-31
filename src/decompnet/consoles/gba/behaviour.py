"""The GBA's half of the behaviour check (app/behaviour.py), its `Console.behaviour` part: one call the reference emulator
recorded, replayed to its return in gba-recomp's hardware model (matched/headless.py `replay`) twice from the same memory
and registers, on the ROM's own code and with the function's matched C (every other function the ROM's code, so what
differs is that function's), and what differs: r0 (r1 for a 64-bit result) as the C's return type says (AAPCS: r0-r3 and
r12 are not results), and all memory but the dead stack below the call's sp, the registers that only tell the time, and
the save.

The replay takes no interrupts. The model is not the console, and when a call runs changes what a hardware register or a
timer reads, so each side runs three times at different moments of a frame: a call whose ROM code doesn't return, or does
something else at another moment, is inconclusive, never a difference of the C's (the ROM-only run is the control).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

UNIT = "frames"
CANDIDATES = False  # compare_candidate_behaviour has no disposable GBA build yet (ROADMAP.md)
INTRO = ("each replayed from the same memory and registers on the ROM's own code and with its matched C (the functions it "
         "calls run the ROM's code):")
MEANS = ("A difference is the matched C doing something the original doesn't, once built by another compiler: its "
         "declarations, types, what it returns or what it leaves uninitialised.")
RUNS = "building your matched C the first time"
# Variations of a recorded call (app/behaviour_variations.py): AAPCS's argument registers (a float is a word in them),
# and seconds a side has. The C has longer, so a busy computer isn't taken for a call that doesn't return.
ARGUMENTS = (0, 1, 2, 3)
FLOATS = ()
VARIED_SECONDS = (15, 60)
PHASES = (0, 99_000, 223_000)  # cycles into a frame: on screen, further down it, in the vertical blank
DEAD_SLACK = 0x400  # bytes below the deepest the ROM's code pushed that the C's own frames may use
RESUME = range(0x0F000000, 0x0F000400)  # where runtime.c's C is told to return to
# I/O registers that only say what time it is, or who is asking: DISPSTAT's flags, VCOUNT, the sound FIFOs, the timers'
# counts, serial, KEYINPUT, IF and HALTCNT
_VOLATILE = ((0x004, 1, 0x07), (0x006, 2, 0xFF), (0x0A0, 8, 0xFF), (0x100, 2, 0xFF), (0x104, 2, 0xFF), (0x108, 2, 0xFF),
             (0x10C, 2, 0xFF), (0x120, 16, 0xFF), (0x130, 2, 0xFF), (0x202, 2, 0xFF), (0x301, 1, 0xFF))
_WIDTHS = {"void": 0, "i1": 1, "i8": 1, "i16": 2, "i64": 8, "double": 8}  # (a pointer, float or i32: 4)
_WHY = {"waits": "it waits for an interrupt, which a replay never takes",
        "stuck": "it didn't return: it waits on a hardware register, or on something only the running game changes",
        "stack": "it returned with its stack moved: it doesn't go back to its caller the usual way"}


@dataclass
class Side:
    """The matched build, ready to replay calls."""
    rom: Path
    library: Path
    log: object
    built: dict[str, int]  # {function: address} whose C is in the library
    refused: dict[str, str]  # {function: why it isn't}
    returns: dict[str, str] = field(default_factory=dict)  # {function: its C's return type, as the IR writes it}
    takers: set[str] = field(default_factory=set)  # declared void, though a caller takes their result


def prepare(net, slug: str, proj, console, log, stop=lambda: False, attempts: dict[str, str] | None = None) -> Side:
    """Build the matched C (what changed since the last build) and the headless player. `attempts`: {function: saved C that
    doesn't match}, built with the matched C (whose calls say whose result is taken) in a folder of its own."""
    from ... import toolchains
    from ...app import matched_play
    from ...app.analysis_image import original_path
    from ...app.recompile import build_turn
    from ...network import NetworkError
    from . import labels
    from .matched import headless

    kit = console.matched_build
    folder = kit.folder(Path(proj["root"]))
    if attempts is None:
        with build_turn(folder, log, stop, resource="matched build", slug=slug):
            summary = matched_play.build(net, slug, log, stop)
    else:
        folder = Path(proj["root"]) / "build" / "gba-native" / "proof"
        with build_turn(folder, log, stop, resource="matched build", slug=slug):
            with net.progress.view():
                inputs = matched_play._inputs(net, proj, console, attempts)
            try:
                summary = kit.build(inputs["functions"], inputs["total"], labels.resolver(inputs["address"]), inputs["thumb"], inputs["image"], folder,
                                    log, stop, every=matched_play._every(console, inputs))
            except (kit.BuildError, toolchains.ToolchainError) as error:
                raise NetworkError(str(error)) from None
    try:
        headless.program(log)  # (now, not beside each call)
    except headless.HeadlessError as error:
        raise NetworkError(str(error)) from None
    built = {f["name"]: f["vram"] for f in summary["built"]}
    returns = {}
    for name, vram in built.items():
        try:
            returns[name] = json.loads((folder / "o" / f"{vram:08x}.json").read_text(encoding="utf-8"))["returns"]
        except (OSError, ValueError, KeyError):
            returns[name] = "i32"
    try:
        calls = json.loads((folder / "calls.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        calls = {}
    takers = {r["callee"] for records in calls.values() for r in records if r.get("kind") == "void-result"}
    return Side(original_path(proj, net.cfg(proj)), kit.library(folder), log, built,
                {f["name"]: f["why"] for f in summary["refused"]}, returns, takers)


def argument_name(index: int) -> str:
    return f"r{index}"


def is_address(value: int) -> bool:
    from ...arch.arm_call_hints import MEMORY

    return any(low <= value & ~1 < high for low, high in MEMORY)


def places(types: list[str]) -> list[tuple[str, int] | None]:
    """Where agbcc's calls pass parameters of these types: ("gpr", n), or ("stack", bytes above sp) past the fourth
    word. None: a 64-bit one, which takes two."""
    from ...app.behaviour_variations import declared_kind

    out: list[tuple[str, int] | None] = []
    word = 0
    for ctype in types:
        wide = declared_kind(ctype)[1] == 8
        out.append(None if wide else ("gpr", word) if word < 4 else ("stack", 4 * (word - 4)))
        word += 2 if wide else 1
    return out


def place_name(place: tuple[str, int], index: int) -> str:
    return argument_name(place[1]) if place[0] == "gpr" else f"argument {index + 1}"


def locate(recording, place: tuple[str, int]) -> tuple[str, int]:
    return ("memory", recording.gpr[13] + place[1]) if place[0] == "stack" else place


def current(recording, where: tuple[str, int], width: int) -> int | None:
    return recording.read(where[1], width) if where[0] == "memory" else recording.gpr[where[1]]


def vary(base: Path, out: Path, changes: list[tuple[tuple[str, int], int, int]]) -> None:
    """The recording `base` with [(where, bytes, value)] changed, written as `out`. What is in the cartridge stays:
    a dump doesn't hold it, and the game can't change it."""
    from .emulator import REGIONS

    head, _, rom = Path(f"{base}.state").read_text().partition("\n")
    words = head.split()
    memory = bytearray(Path(f"{base}.mem").read_bytes())
    for (kind, n), width, value in changes:
        if kind == "gpr":
            words[1 + n] = f"{value:08x}"
            continue
        for start, size, at in REGIONS:
            if start <= n and n + width <= start + size:
                memory[at + n - start:at + n - start + width] = value.to_bytes(width, "little")
    Path(f"{out}.state").write_text(" ".join(words) + "\n" + rom)
    Path(f"{out}.mem").write_bytes(memory)


def result_width(returns: str, taken: bool) -> int:
    """The bytes of r0 (and r1) that are the function's result: none for a void one, unless a caller takes it."""
    width = _WIDTHS.get(returns, 4)
    return 4 if not width and taken else width


def _clean(memory: bytes) -> bytearray:
    """The memory with the registers that only tell the time zeroed."""
    from .emulator import REGIONS

    io = next(at for base, _, at in REGIONS if base == 0x04000000)
    out = bytearray(memory)
    for offset, size, mask in _VOLATILE:
        for i in range(io + offset, io + offset + size):
            out[i] &= ~mask & 0xFF
    return out


def _dead(sp: int, low: int) -> range:
    """The offsets in a dump of the stack below the call's `sp`: the callee's frames, not its effects."""
    from .emulator import REGIONS

    for base, size, offset in REGIONS:
        if base <= sp - 1 < base + size:
            top = sp - base
            return range(offset + max(0, min(low, sp) - base - DEAD_SLACK), offset + top)
    return range(0)


def _address(offset: int) -> int | None:
    """The address a dump's offset is, or None past it (the save)."""
    from .emulator import REGIONS

    return next((base + offset - at for base, size, at in REGIONS if at <= offset < at + size), None)


def _ranges(a: bytes, b: bytes, skip: range) -> list[tuple[int, int]]:
    """(first offset, words) of each run of words that differ (runs 16 bytes apart are one)."""
    out: list[list[int]] = []
    for block in range(0, max(len(a), len(b)), 256):
        if a[block:block + 256] == b[block:block + 256]:
            continue
        for at in range(block, min(block + 256, max(len(a), len(b))), 4):
            if a[at:at + 4] == b[at:at + 4] or at in skip and at + 3 in skip:
                continue
            if out and at - out[-1][1] <= 16:
                out[-1][1] = at + 4
                out[-1][2] += 1
            else:
                out.append([at, at + 4, 1])
    return [(start, words) for start, _, words in out]


def _word(data: bytes, at: int) -> int:
    return int.from_bytes(data[at:at + 4], "little")


def _return_address(recording, value: int) -> bool:
    """A value that is where a Thumb call returns to: the instruction before it is a bl."""
    if not value & 1 or not 0x08000004 <= value < 0x0A000000:
        return False
    first, second = recording.read((value & ~1) - 4, 2), recording.read((value & ~1) - 2, 2)
    return first is not None and second is not None and first >> 11 == 0b11110 and second >> 11 == 0b11111


def compare_results(recording, before: bytes, rom: dict, c: dict, sp: int, width: int, label,
                    notes: list | None = None) -> list[str]:
    """What differs between two replays ({"r0", "r1", "low", "memory" bytes}) of one call, the ROM's and the matched C's:
    the result (`width` bytes of r0 and r1), then memory. A word where the ROM's code stored a return address and the C
    its own, or both point into the dead stack, goes to `notes`: C has neither."""
    out = []
    if width:
        mask = (1 << 8 * min(width, 4)) - 1
        if rom["r0"] & mask != c["r0"] & mask:
            out.append(f"r0: the ROM's code {rom['r0'] & mask:08X}, your C {c['r0'] & mask:08X}")
        if width == 8 and rom["r1"] != c["r1"]:
            out.append(f"r1: the ROM's code {rom['r1']:08X}, your C {c['r1']:08X}")
    a, b = _clean(rom["memory"]), _clean(c["memory"])
    dead = _dead(sp, rom["low"])
    stack = range(min(rom["low"], sp) - DEAD_SLACK, sp)
    found = []
    for start, words in _ranges(a, b, dead):
        mine, theirs = _word(a, start), _word(b, start)
        if words == 1 and (theirs in RESUME and _return_address(recording, mine) or mine in stack and theirs in stack):
            if notes is not None:
                notes.append(f"{label(_address(start) or 0)}: an address C doesn't have ({mine:08X} on the ROM's code, "
                             f"{theirs:08X} from your C)")
            continue
        found.append((start, words))
    for start, words in found[:12]:
        address = _address(start)
        name = label(address) if address is not None else f"the save +0x{start - len(before):X}"
        was = f", before the call {_word(before, start):08X}" if address is not None else ""
        out.append(f"memory at {name} ({words} words): the ROM's code {_word(a, start):08X}, your C "
                   f"{_word(b, start):08X}{was}")
    if len(found) > 12:
        out.append(f"... {len(found) - 12} more ranges")
    return out


def _loaded(runs) -> list[dict]:
    return [{"r0": r.r0, "r1": r.r1, "low": r.low, "memory": Path(r.memory).read_bytes()} for r in runs]


def one_call(side: Side, name: str, vram: int, base: Path, label, varied: bool = False) -> tuple[str, list[str], dict]:
    """One recorded call of `name` (base.state, base.mem) both ways: ("same" | "differs" | "inconclusive" | "error",
    what differs or why, {"args", "v0", "notes", "runtime"}). `varied`: a changed one, which the game may never make:
    the ROM's code dying on it says nothing, and the C dying where the ROM's code returns is a difference."""
    from .emulator import read_recording
    from .matched import headless

    recording = read_recording(base)
    info = {"args": [recording.gpr[i] for i in range(4)], "runtime": [], "notes": []}
    if name not in side.built:
        return "error", [f"its C isn't in the build: {side.refused.get(name, 'it is not matched')}"], info
    before = Path(f"{base}.mem").read_bytes()
    memory = Path(f"{base}.mem")

    def calls(tag):
        return [(recording.pc, recording.gpr, recording.cpsr, memory, Path(f"{base}.{tag}{n}"), phase)
                for n, phase in enumerate(PHASES)]

    limits = [{"timeout": seconds} for seconds in VARIED_SECONDS] if varied else [{}, {}]
    rom, _ = headless.replay(side.rom, calls("rom"), log=side.log, **limits[0])
    if died := next((r for r in rom if r.status == "died"), None):
        return "inconclusive" if varied else "error", [f"the ROM's code couldn't be replayed: {died.why}"], info
    if bad := next((r for r in rom if r.status != "ok"), None):
        return "inconclusive", [f"the ROM's own code can't be replayed here: {_WHY.get(bad.status, bad.status)}"], info
    c, ran = headless.replay(side.rom, calls("c"), library=side.library, only=vram, log=side.log, **limits[1])
    if died := next((r for r in c if r.status == "died"), None):
        return "differs" if varied else "error", [f"your C couldn't be run: {died.why}"], info
    if not ran.get(vram & ~1):
        return "error", ["its C never ran: the library didn't answer for its address"], info
    stopped = [r for r in c if r.status != "ok"]
    if len(stopped) == len(c):
        return "differs", [f"your C didn't get back: {_WHY.get(stopped[0].status, stopped[0].status)}"], info
    if stopped:
        return "inconclusive", ["your C got back at some moments of a frame and not at others"], info
    rom, c = _loaded(rom), _loaded(c)
    sp = recording.gpr[13]
    width = result_width(side.returns.get(name, "i32"), name in side.takers)
    for runs, whose in ((rom, "the ROM's own code"), (c, "your C")):
        if any(compare_results(recording, before, runs[0], other, sp, width, label) for other in runs[1:]):
            return "inconclusive", [f"what {whose} does here depends on when it runs (it reads a hardware register or a "
                                    "timer), so the two can't be compared"], info
    notes: list[str] = []
    found = compare_results(recording, before, rom[0], c[0], sp, width, label, notes)
    info.update(v0=c[0]["r0"], notes=notes, width=width)
    return ("differs" if found else "same"), found, info


def check(side: Side, name: str, vram: int, base: Path, label, varied: bool = False) -> tuple[str, list[str], dict]:
    return one_call(side, name, vram, base, label, varied)


def heading(info: dict) -> str:
    return "r0-r3 " + " ".join(f"{a:08X}" for a in info["args"])


def reached(info: dict) -> str:
    return ""


def result(info: dict) -> str:
    return f"r0 {info['v0']:08X}" if info.get("width") else "memory the same"
