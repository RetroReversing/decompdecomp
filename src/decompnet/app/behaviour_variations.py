"""Seeded variations of a recorded call, for the behaviour check (app/behaviour.py; docs/N64RECOMP.md, phase 1).

A recorded call shows one path through a function: the branches it didn't take aren't compared. Once a recorded call
agrees, its arguments and the scalar fields its pointer arguments reach are changed a little and the same changed state
runs on both sides, as OpenRoad64 does (github.com/MistakenMuffins/OpenRoad64, MIT: tests/original/calls.hpp).

- What can change (`Planner`): the arguments, as the matched C declares them (else as the code reads them:
  `Arch.call_hints`), and the fields the function reads through them, with those its callees read where the struct
  layouts were recovered (structs.py). Never a pointer, nor a word that holds an address, nor a null one known to be a
  pointer: a wild pointer only crashes both sides.
- How (`changed`): from random.Random(seed, function's address, call, variation), so a variation's number and the seed
  give the same change on any computer. The constants the function's code compares with are tried often: they are where
  its branches are.
- What it means: a changed state may be one the game never reaches, so a difference is reported as a variation's, apart
  from recorded calls'. A variation whose original side crashes, doesn't return or reaches a stub of the runtime says
  nothing (inconclusive): the console's `check(..., varied=True)` tells.

The console's half (consoles/n64/behaviour.py, consoles/gba/behaviour.py) says where its calling convention puts
arguments (`places`), what an address looks like (`is_address`) and writes a changed recording (`vary`).
"""
from __future__ import annotations

import math
import random
import re
import struct
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import arch as architectures
from .. import structs

SEED = 1
COUNT = 16  # variations of each agreeing call (compare_behaviour)
MOST = 64
SECONDS = 30.0  # no new variation of a function starts after this long
BATCH_COUNT = 4  # and of each function's first call (Check behaviour)
BATCH_SECONDS = 8.0
DEPTH = 2  # pointer fields followed from an argument
FIELDS = 200  # fields considered of one function: a type can have hundreds, each read from the recording
TOGETHER = 4  # values changed at once, at most
LARGEST = 1e6  # a changed float's magnitude: past an s32, a float to integer conversion differs by processor
_INTEGERS = {"char": (1, True), "s8": (1, True), "signed char": (1, True), "u8": (1, False), "unsigned char": (1, False),
             "bool": (1, False), "short": (2, True), "s16": (2, True), "short int": (2, True), "signed short": (2, True),
             "u16": (2, False), "unsigned short": (2, False), "unsigned short int": (2, False),
             "s64": (8, True), "u64": (8, False), "long long": (8, True), "unsigned long long": (8, False)}
_FLOATS = {"f32": 4, "float": 4, "f64": 8, "double": 8}
_NUMBER = re.compile(r"^#?(-?(?:0x[0-9A-Fa-f]+|\d+))$")


@dataclass(frozen=True)
class Target:
    """One value a variation can change: `where` is ("gpr", n), ("fpr", n) or ("memory", address)."""
    where: tuple[str, int]
    name: str
    now: int  # its bits in the recorded call
    width: int = 4  # what is written there
    kind: str = "int"  # or "float"
    value_width: int = 4  # what the value must fit (a u8 argument is passed in a whole word)
    signed: bool = True
    own: bool = True  # an argument, or a field this function itself reads (a layout's others: its callees')


@dataclass
class Plan:
    targets: list[Target] = field(default_factory=list)
    constants: list[int] = field(default_factory=list)
    floats: list[float] = field(default_factory=list)


@dataclass
class Outcome:
    """What the variations of one call gave. `differs`: the first that did, {"variation", "changed", "found"}."""
    seed: int
    asked: int
    ran: int = 0
    same: int = 0
    inconclusive: int = 0
    differs: dict | None = None
    why: str = ""  # nothing ran because of this, or it stopped early

    def saved(self) -> dict:
        out = {"seed": self.seed, "ran": self.ran, "same": self.same, "inconclusive": self.inconclusive}
        if self.differs:
            out["differs"] = {**self.differs, "found": self.differs["found"][:6]}
        return out | ({"why": self.why} if self.why else {})


def declared_kind(ctype: str) -> tuple[str, int, bool]:
    """("pointer" | "int" | "float", bytes, signed) of a parameter's type; a name nobody knows here is a word."""
    if "*" in ctype or "&" in ctype or "[" in ctype:
        return "pointer", 4, False
    if ctype in _FLOATS:
        return "float", _FLOATS[ctype], True
    width, signed = _INTEGERS.get(ctype, (4, True))
    return "int", width, signed


def code_constants(asm: str) -> tuple[list[int], list[float]]:
    """The numbers a function's code compares and builds, as integers and as the floats `lui` starts: not an offset
    of a load, a branch's target, a shift or the stack's size."""
    integers, floats = set(), set()
    for line in (asm or "").splitlines():
        line = re.sub(r"/\*.*?\*/", " ", line).split("//")[0].strip()
        op, _, rest = line.partition(" ")
        if not rest or any(c in rest for c in "([%") or re.search(r"\bsp\b", rest) or op.startswith(("sll", "srl", "sra", "lsl", "lsr", "asr", "b", "j")):
            continue
        number = _NUMBER.match(rest.split(",")[-1].strip())
        if not number:
            continue
        value = int(number[1], 0)
        if op == "lui":
            real = _float(value << 16 & 0xFFFFFFFF)
            if 1e-3 <= abs(real) <= LARGEST:
                floats.add(real)
        elif -0x8000 <= value <= 0xFFFF:
            integers.add(value)
    return sorted(integers), sorted(floats)


def _float(bits: int, width: int = 4) -> float:
    """The float these bits are; 0 for one that isn't an ordinary number."""
    value = struct.unpack(">f" if width == 4 else ">d", bits.to_bytes(width, "big"))[0]
    return value if math.isfinite(value) else 0.0


def _bits(value: float, width: int) -> int:
    return int.from_bytes(struct.pack(">f" if width == 4 else ">d", value), "big")


def _signed(value: int, width: int) -> int:
    value &= (1 << 8 * width) - 1
    return value - (1 << 8 * width) if value >> (8 * width - 1) else value


class Planner:
    """What can change in a project's recorded calls. One lock: the project's rows, layouts and names are read by
    several comparisons at once, and the layouts are recovered once, for the first."""

    def __init__(self, net, proj, console, side_of):
        self.net, self.proj, self.console, self.side_of = net, proj, console, side_of
        self.lock = threading.Lock()

    def plan(self, name: str, base: Path) -> Plan:
        recording = self.console.emulator.read_recording(Path(base))
        with self.lock, self.net.progress.view():
            fn = self.net.project_store(self.proj["id"]).one(
                "SELECT * FROM functions WHERE project_id=? AND name=?", self.proj["id"], name)
            asm = self.net._asm_text(fn, self.proj) if fn["asm"] else ""
            layouts = self.net.structs(self.proj, fn)
        if hasattr(recording, "code"):  # (a reader that decodes the function's own bytes: ARM)
            recording.code = bytes(fn["target"] or b"")
        reader = getattr(architectures.get(self.proj["arch"]), "call_hints", None)
        hints = reader(asm, [recording]) if reader else {}
        return plan(self.side_of, recording, hints, structs.parameter_types(fn["matched_source"] or "", name),
                    layouts, fn["vram"], asm)


def plan(side_of, recording, hints: dict, declared: list[str], layouts, vram: int, asm: str) -> Plan:
    """The values of one recorded call that a variation can change, and the constants worth trying."""
    found: list[Target] = []
    taken: set[tuple[str, int]] = set()  # registers, and each byte of memory

    def add(target: Target) -> None:
        cells = ({("memory", target.where[1] + i) for i in range(target.width)} if target.where[0] == "memory"
                 else {target.where})
        if len(found) < FIELDS and not cells & taken:
            taken.update(cells)
            found.append(target)

    narrow = {int(k): v for k, v in (hints.get("narrow") or {}).items()}
    pointers = {f["arg"] for f in hints.get("fields", [])}
    arguments = [(*declared_kind(t), place) for t, place in zip(declared, side_of.places(declared), strict=True)]
    if not declared:  # C nobody can read a prototype from: what the code takes from the argument registers
        arguments = [("pointer" if i["arg"] in pointers or i["kind"] == "pointer" else "int", 4, True,
                      ("gpr", side_of.ARGUMENTS[i["arg"]])) for i in hints.get("ints", [])]
        arguments += [("float", 4, True, ("fpr", side_of.FLOATS[i["arg"]])) for i in hints.get("floats", [])]
    for index, (kind, width, signed, place) in enumerate(arguments):
        if place is None:
            continue
        where = side_of.locate(recording, place)
        now = side_of.current(recording, where, width if kind == "float" else 4)
        if kind == "pointer" or now is None or kind == "int" and (width == 8 or side_of.is_address(now)):
            continue
        register = side_of.ARGUMENTS.index(place[1]) if place[0] == "gpr" else None
        if kind == "int" and width == 4 and register in narrow:  # (the code's own mask: no caller passes more)
            width, signed = int(narrow[register][1:]) // 8, narrow[register][0] == "s"
        add(Target(where, side_of.place_name(place, index), now, width if kind == "float" else 4, kind, width, signed))

    def through(base: int, name: str, fields, own: bool, depth: int) -> None:
        for offset, width, kind, signed, pointee in fields:
            address = base + offset
            now = recording.read(address, width) if width in (1, 2, 4, 8) and not address % min(width, 4) else None
            if now is None:
                continue
            label = f"{name}+0x{offset:X}" if offset >= 0 else f"{name}-0x{-offset:X}"
            if pointee is not None:
                if depth < DEPTH and side_of.is_address(now):
                    through(now, f"*({label})", _fields(layouts, pointee), False, depth + 1)
            elif kind == "float" and width >= 4 or not (width == 4 and side_of.is_address(now)):
                kind = kind if width >= 4 else "int"
                add(Target(("memory", address), label, now, width, kind, width, signed, own))

    bases = {i: recording.gpr[r] & 0xFFFFFFFF for i, r in enumerate(side_of.ARGUMENTS)}
    types = {}
    if layouts is not None:
        types = {i: layouts.type_of((structs.ARGUMENT, vram, i)) for i in bases}
    for i, base in bases.items():
        if not side_of.is_address(base):
            continue
        known = {f[0]: f for f in _fields(layouts, types[i])} if types.get(i) is not None else {}
        own = [(f["offset"], f["width"], "float" if f.get("float") else "int", f.get("signed") is not False,
                known.get(f["offset"], (None,) * 5)[4])
               for f in hints.get("fields", []) if f["arg"] == i and "load" in f["kinds"]]
        name = side_of.argument_name(i)
        through(base, name, own, True, 0)
        through(base, name, known.values(), False, 0)
    integers, floats = code_constants(asm)
    return Plan(found, integers, floats)


def _fields(layouts, type_id) -> list[tuple]:
    """(offset, bytes, "int" | "float", signed, the type it points to) of each field of a recovered struct."""
    if layouts is None or type_id is None:
        return []
    return [(f.offset, f.size, "float" if f.kind == "f" else "int", f.kind != "u", f.points_to)
            for f in layouts.layout(type_id).fields if f.kind != "v"]


def _integer(rng: random.Random, target: Target, constants: list[int]) -> int:
    width = target.value_width
    low, high = (-(1 << 8 * width - 1), (1 << 8 * width - 1) - 1) if target.signed else (0, (1 << 8 * width) - 1)
    now = _signed(target.now, width) if target.signed else target.now & ((1 << 8 * width) - 1)
    # A large multiple of 4 is usually a size or an offset, so it stays one: a word at an odd address stops the console,
    # and each side's build writes it in its own way. What isn't negative stays so, but for -1, which often means none:
    # asked for -444,167 bytes, a game's allocator wrote wherever that led.
    step = 4 if abs(now) >= 64 and not now % 4 else 1
    least = (0 if step == 4 else -1) if now >= 0 else low
    ways: list[Callable[[], int]] = [
        lambda: now + step * rng.choice((-4, -3, -2, -1, 1, 2, 3, 4)),
        lambda: now ^ step << rng.randrange(8 * min(width, 2) - (2 if step == 4 else 0)),
        lambda: step * rng.randint(0, 16),
        lambda: step * rng.randint(min(0, 2 * now) // step, (max(0, 2 * now) + 8) // step),
        lambda: 0 if step == 4 else rng.choice((0, 1, -1) if width >= 4 else (0, 1, -1, low, high))]
    if constants:
        ways += [lambda: rng.choice(constants), lambda: rng.choice(constants) + rng.choice((-1, 0, 1))] * 2
    value = now
    for _ in range(8):  # (a way that gives the value it has already, or one that doesn't fit: another)
        value = rng.choice(ways)()
        if value != now and low <= value <= high and (value >= least or value in constants):
            break
    else:
        value = now + 1 if now < high else now - 1
    return value


def _real(rng: random.Random, target: Target, constants: list[float]) -> float:
    now = max(-LARGEST, min(LARGEST, _float(target.now, target.width)))
    ways: list[Callable[[], float]] = [
        lambda: 0.0, lambda: -now, lambda: now * rng.uniform(-2, 2), lambda: now + rng.uniform(-1, 1),
        lambda: rng.choice((-1.0, 1.0)), lambda: rng.uniform(-1000, 1000)]
    if constants:
        ways += [lambda: rng.choice(constants) * rng.choice((-1, 1)),
                 lambda: rng.choice(constants) + rng.uniform(-1, 1)] * 2
    for _ in range(8):
        value = rng.choice(ways)()
        if _bits(value, target.width) != target.now:
            return value
    return now + 1.0


def changed(plan: Plan, seed: int, vram: int, call: int, number: int) -> list[tuple[Target, int]]:
    """Variation `number` of a call: [(what changes, its new bits)], always the same for the same arguments."""
    rng = random.Random(f"{seed}:{vram:08X}:{call}:{number}")
    left = list(plan.targets)
    count = 1 if rng.random() < 0.5 else rng.randint(1, TOGETHER)
    out = []
    while left and len(out) < count:
        target = rng.choices(left, [4 if t.own else 1 for t in left])[0]
        left.remove(target)
        value = (_bits(_real(rng, target, plan.floats), target.width) if target.kind == "float"
                 else _integer(rng, target, plan.constants) & ((1 << 8 * target.width) - 1))
        out.append((target, value))
    return out


def said(target: Target, value: int) -> str:
    """`a1 5 -> 0`, `a0+0x10 (80123450) 1.5 -> -1.5`."""
    def show(bits: int) -> str:
        if target.kind == "float":
            return f"{_float(bits, target.width):g}"
        return str(_signed(bits, target.value_width) if target.signed else bits & ((1 << 8 * target.value_width) - 1))
    at = f" ({target.where[1]:08X})" if target.where[0] == "memory" else ""
    return f"{target.name}{at} {show(target.now)} -> {show(value)}"


def run(planner: Planner, side, name: str, vram: int, base: Path, label, call: int, *, seed: int = SEED,
        count: int = COUNT, seconds: float = SECONDS, stop: Callable[[], bool] = lambda: False) -> Outcome:
    """Variations 1 to `count` of one recorded call that agreed, to the first that differs. None starts after
    `seconds`: a run that was cut short says so, and the variations it did run are the ones any run gives."""
    out = Outcome(seed, count)
    if count <= 0:
        return out
    side_of = planner.side_of
    work = Path(f"{base}.variation")
    try:
        plan = planner.plan(name, base)
        if not plan.targets:
            out.why = "it takes no number and reads none through its arguments"
            return out
        started = time.monotonic()  # (the first plan of a game recovers its struct layouts: not this function's time)
        for number in range(1, count + 1):
            if stop() or time.monotonic() - started >= seconds:
                out.why = "stopped" if stop() else f"out of time after {seconds:.0f} s"
                break
            changes = changed(plan, seed, vram, call, number)
            side_of.vary(base, work, [(t.where, t.width, value) for t, value in changes])
            verdict, found, _ = side_of.check(side, name, vram, work, label, varied=True)
            out.ran += 1
            if verdict == "same":
                out.same += 1
            elif verdict == "differs":
                out.differs = {"variation": number, "changed": [said(t, v) for t, v in changes], "found": found}
                break
            else:
                out.inconclusive += 1
    except Exception as error:  # noqa: BLE001 (the recorded call's verdict stands without its variations: said, not raised)
        out.why = f"they failed: {error}"
    finally:
        for f in work.parent.glob(work.name + ".*"):
            f.unlink(missing_ok=True)  # (megabytes each; the seed and the number give them again)
    return out


def lines(out: Outcome, call: int) -> list[str]:
    """compare_behaviour's lines under the call that was varied."""
    if not out.ran:
        return [f"    no variations: {out.why}"] if out.why else []
    counts = (f"{out.same} of {out.ran} the same" + (f", {out.inconclusive} can't be told" if out.inconclusive else "")
              + (f" ({out.why}, {out.asked} asked for)" if out.why else ""))
    said = [f"    variations (seed {out.seed}): {counts}"]
    if out.differs:
        said.append(f"    variation {out.differs['variation']} of call {call} (seed {out.seed}) differs, with "
                    + ", ".join(out.differs["changed"]) + ":")
        said += [f"        {f}" for f in out.differs["found"]]
    return said
