"""The N64's half of the behaviour check (app/behaviour.py), its `Console.behaviour` part: one recorded call run through
the function's recompiled C (N64Recomp: the game's own instructions, so it behaves as the original) and through the port's
build of its decompiled C (port/wasm: the host's PORT_CALL, from the project's last save), and what differs: the results
($v0, $v1, $f0) and memory outside the call's frames.
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

STACK = 0x10000  # bytes below a call's $sp that are the callee's frames, not its effects
UNIT = "VIs"
CANDIDATES = True  # compare_candidate_behaviour builds a disposable port with the candidate (app/candidate_behaviour.py)
INTRO = ("each run through its recompiled C (the original's instructions) and its decompiled C as the port builds it:")
MEANS = ("A difference is the decompiled C doing something the original doesn't, once built by another compiler: its "
         "declarations, types or what it returns.")
RUNS = "building the recompiled and decompiled C the first time"


@dataclass
class Side:
    """Both builds, ready to run calls."""
    console: object
    harness: object
    program: Path
    rom: Path
    takers: set[str]


def _state(path: Path) -> dict:
    words = path.read_text().split()
    return {"pc": int(words[0], 16), "gpr": [int(w, 16) for w in words[1:33]],
            "fpr": [int(w, 16) for w in words[35:67]]}


def _result(path: Path) -> tuple[int, ...]:
    words = path.read_text().split()
    return (*(int(x, 16) for x in words[:4]), int(words[4]) if len(words) > 4 else 1)


def v0_takers(program: Path) -> set[str]:
    """Functions declared void whose $v0 a caller takes (the build's calls.json, port/wasm/calls.py): their $v0 is a
    result; any other void function's is whatever its last instruction left, and not compared."""
    import json
    try:
        found = json.loads((Path(program).parent / "calls.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {r["callee"] for records in found.values() for r in records if r.get("kind") == "void-result"}


def _port(net, slug: str, log) -> tuple[Path, Path]:
    """The port's program (built from the last save, only what changed) and the ROM it runs."""
    from ...port.wasm import build, play
    repo, cfg, rom = play.game(net, slug)
    program = build.build(repo, console=cfg.get("platform", "n64"), log=log, **play.inputs(net, slug, log))
    return program, rom


def _port_call(program: Path, rom: Path, vram: int, state: Path, rdram: Path, out: Path, timeout=60) -> dict:
    env = {**os.environ, "PORT_CALL": f"{vram:08X}", "PORT_CALL_STATE": str(state), "PORT_CALL_RDRAM": str(rdram),
           "PORT_CALL_OUT": str(out)}
    try:
        done = subprocess.run([str(program), str(rom)], cwd=program.parent, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"didn't return within {timeout:.0f} s (a thread waiting on another?)"}
    result = Path(f"{out}.result")
    if done.returncode or not result.is_file():
        return {"ok": False, "error": (done.stderr.strip().splitlines() or [f"stopped ({done.returncode})"])[-1]}
    v0, v1, f0, f1, kind = _result(result)
    return {"ok": True, "v0": v0, "v1": v1, "f0": f0, "f1": f1, "kind": kind, "rdram": Path(f"{out}.rdram")}


def _return_address(memory: bytes, value: int) -> bool:
    """A value that is where a call returns to: the instruction two words before it is a jal or jalr."""
    if not 0x80000008 <= value < 0x80000000 + len(memory) or value & 3:
        return False
    o = (value - 8) & 0x1FFFFFFF
    word = int.from_bytes(memory[o:o + 4], "big")
    return word >> 26 == 3 or (word >> 26 == 0 and word & 0x3F == 9)


def compare_calls(before: bytes, recomp: dict, port: dict, sp: int, label, v0_taken: bool = True,
                  notes: list | None = None) -> list[str]:
    """What differs between the recompiled and the decompiled call: what the function returns (the registers that
    hold it: $v0 for a word, $v0 and $v1 for 64 bits, $f0 ($f1) for a float (double); a void function's $v0 only
    when a caller takes it), then memory outside the stack. A word where the recompiled C stored a return address
    and the decompiled C 0 goes to `notes` instead: C has no $ra (a game's heap that records who called it), so a
    port can't store it, and nothing else about the call differs for it."""
    from .emulator import differences
    out = []
    kind = port.get("kind", 1)
    registers = {0: ("v0",) if v0_taken else (), 1: ("v0",), 2: ("v0", "v1"), 3: ("f0",), 4: ("f0", "f1")}[kind]
    for key, name in (("v0", "$v0"), ("v1", "$v1"), ("f0", "$f0"), ("f1", "$f1")):
        if key in registers and recomp[key] != port[key]:
            out.append(f"{name}: recompiled {recomp[key]:08X}, decompiled {port[key]:08X}")
    a, b = recomp["rdram"].read_bytes(), port["rdram"].read_bytes()
    ranges = [r for r in differences(a, b, 0x80000000, 0x80000000 + min(len(a), len(b)))
              if not sp - STACK <= r[0] < sp]
    real = []
    for start, end, words in ranges:
        mine = int.from_bytes(a[start & 0x1FFFFFFF:(start & 0x1FFFFFFF) + 4], "big")
        theirs = int.from_bytes(b[start & 0x1FFFFFFF:(start & 0x1FFFFFFF) + 4], "big")
        if words == 1 and theirs == 0 and _return_address(before, mine):
            if notes is not None:
                notes.append(f"{label(start)}: the recompiled C stored the return address {mine:08X}, which C "
                             "doesn't have")
            continue
        real.append((start, end, words))
    ranges = real
    for start, end, words in ranges[:12]:
        mine = int.from_bytes(a[start & 0x1FFFFFFF:(start & 0x1FFFFFFF) + 4], "big")
        theirs = int.from_bytes(b[start & 0x1FFFFFFF:(start & 0x1FFFFFFF) + 4], "big")
        was = int.from_bytes(before[start & 0x1FFFFFFF:(start & 0x1FFFFFFF) + 4], "big")
        out.append(f"memory at {label(start)} ({words} words to {end:08X}): recompiled {mine:08X}, decompiled "
                   f"{theirs:08X}, before the call {was:08X}")
    if len(ranges) > 12:
        out.append(f"... {len(ranges) - 12} more ranges")
    return out


def prepare(net, slug: str, proj, console, log, stop=lambda: False) -> Side:
    """The recompiled C's harness (Recompile first, when it never ran) and the port's program, with its ROM."""
    from ...app import recompile
    from ...app.analysis_image import original_path
    rom = original_path(proj, net.cfg(proj))
    entry = int.from_bytes(rom.read_bytes()[8:12], "big")
    with recompile.ready(net, slug, proj, console.recompiler, log, stop) as folder:
        harness = console.recompiler.harness(folder, entry, log, stop)
    program, port_rom = _port(net, slug, log)
    return Side(console, harness, program, port_rom, v0_takers(program))


def one_call(console, harness, program, port_rom, vram: int, base: Path, label,
             v0_taken: bool = True) -> tuple[str, list[str], dict]:
    """One recorded call (base.state, base.rdram) both ways: ("same" | "differs" | "error", what differs or why,
    {"v0", "runtime", "args"})."""
    state, rdram = Path(f"{base}.state"), Path(f"{base}.rdram")
    regs = _state(state)
    sp = regs["gpr"][29] & 0xFFFFFFFF
    info = {"args": [regs["gpr"][r] & 0xFFFFFFFF for r in (4, 5, 6, 7)], "runtime": []}
    recomp = console.recompiler.run_one(harness, vram, state, rdram, Path(f"{base}.recomp"))
    port = _port_call(program, port_rom, vram, state, rdram, Path(f"{base}.port"))
    if not recomp["ok"] or not port["ok"]:
        return "error", [f"{side} C: {r['error']}" for side, r in (("recompiled", recomp), ("decompiled", port))
                         if not r["ok"]], info
    info.update(v0=port["v0"], runtime=recomp["runtime"])
    notes: list[str] = []
    found = compare_calls(rdram.read_bytes(), recomp, port, sp, label, v0_taken, notes)
    info["notes"] = notes
    return ("differs" if found else "same"), found, info


def check(side: Side, name: str, vram: int, base: Path, label) -> tuple[str, list[str], dict]:
    """`one_call` for the shared half: a recording of `name` (at `vram`)."""
    return one_call(side.console, side.harness, side.program, side.rom, vram, base, label, name in side.takers)


def heading(info: dict) -> str:
    return "a0-a3 " + " ".join(f"{a:08X}" for a in info["args"])


def reached(info: dict) -> str:
    return (f" (the recompiled call reached the runtime's {', '.join(info['runtime'])}: stubs here)"
            if info.get("runtime") else "")


def result(info: dict) -> str:
    return f"$v0 {info['v0']:08X}"
