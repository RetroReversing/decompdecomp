"""Run a GBA game with no window for a number of frames, with the project's matched C or as the ROM alone, and keep what a
check compares: memory and the picture at chosen frames, the sound, one function's calls.

The program (host/, Rust) is built here from the pinned source of gba-recomp's hardware model (gba-core, [gba-core] in
toolchains.toml) with this computer's Rust, which only the checks need: Play uses gba-recomp's released program. The same
ROM and input give the same run. A run without the library is what the ROM does on this hardware model, not on the console.

Formats: `inputs` is "frame:BUTTON+BUTTON,frame:..." (a press holds until the next entry; an empty one lets go). A dump
is the reference emulator's flat image (consoles/gba/emulator: REGIONS, `read`), and a picture its 240x160 pixels of
15-bit colour, so a file from either can be compared with the other's. The sound is 16-bit stereo, 65,536 samples a second.

`replay` runs one function's recorded calls (the reference emulator's recordings) to their returns, on the ROM's code or
with that function's C: the behaviour check (consoles/gba/behaviour.py).

usage: python -m decompnet.consoles.gba.matched.headless ROM --frames N [--library FILE] [--input SCRIPT]
       [--dump FRAME:FILE] [--picture FRAME:FILE] [--audio FILE] [--record ADDRESS[:COUNT]]
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .... import limits
from ..emulator import DUMP_SIZE, REGIONS, read
from . import environment

HERE = Path(__file__).resolve().parent / "host"
TOOL = "gba-core"
OWN = ("Cargo.toml", "Cargo.lock", "src/main.rs")
SOUND_RATE = 65536
__all__ = ["DUMP_SIZE", "REGIONS", "SOUND_RATE", "HeadlessError", "Run", "keys", "read", "run"]
KEYS = {name: 1 << bit for bit, name in enumerate(("A", "B", "SELECT", "START", "RIGHT", "LEFT", "UP", "DOWN", "R", "L"))}


class HeadlessError(RuntimeError):
    pass


@dataclass
class Run:
    text: str = ""
    calls: list[dict] = field(default_factory=list)  # the recorded function's: frame, args, stack, result, start, end
    counts: dict[int, int] = field(default_factory=dict)  # {address: how often its C ran}


def _cargo() -> str | None:
    if found := shutil.which("cargo"):
        return found
    own = Path.home() / ".cargo" / "bin" / ("cargo.exe" if os.name == "nt" else "cargo")
    return str(own) if own.is_file() else None


def _stamp() -> str:
    from ....port.wasm.build import _digest
    return _digest(*((HERE / name).read_bytes() for name in OWN))


def build(dest: Path, log=print) -> None:
    """Build the program beside the hardware model's source in dest/source (toolchains.install calls it)."""
    if (cargo := _cargo()) is None:
        raise HeadlessError("The GBA checks' own player is built on this computer with Rust, which isn't here: install it "
                            "from rustup.rs, then try again. Playing the game doesn't need it.")
    host = dest / "host"
    for name in OWN:
        (host / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / name, host / name)
    log("Building the GBA checks' player from gba-recomp's hardware model")
    env = {**os.environ, "CARGO_TARGET_DIR": str(dest / "target")}
    try:
        done = subprocess.run(limits.capped([cargo, "build", "--release", "--locked", "-j", "3", "--manifest-path", str(host / "Cargo.toml")]),
                              env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise HeadlessError(f"The GBA checks' player couldn't be built: {error}") from None
    exe = "gba-headless" + (".exe" if os.name == "nt" else "")
    if done.returncode:
        raise HeadlessError(f"The GBA checks' player didn't build:\n{done.stderr.strip()[-1500:]}")
    shutil.copy2(dest / "target" / "release" / exe, dest / exe)
    shutil.rmtree(dest / "target", ignore_errors=True)
    (dest / "program.sha256").write_text(_stamp(), encoding="utf-8")


def program(log=print) -> Path:
    """The built program, installed when it is missing and built again when this version's source differs."""
    from .... import toolchains

    dest = toolchains.ensure(TOOL, log=log)
    made = dest / "program.sha256"
    if not made.is_file() or made.read_text(encoding="utf-8") != _stamp():
        build(dest, log)
    return dest / ("gba-headless" + (".exe" if os.name == "nt" else ""))


def keys(script: str) -> str:
    """An input script as the program's frame:mask list."""
    out = []
    for entry in filter(None, "".join(script.split()).upper().split(",")):
        frame, _, names = entry.partition(":")
        pressed = [n for n in names.split("+") if n]
        if not frame.isdigit() or any(n not in KEYS for n in pressed):
            raise HeadlessError(f"{entry!r} isn't a button press: write FRAME:BUTTON+BUTTON with the buttons {', '.join(KEYS)}")
        out.append((int(frame), sum(KEYS[n] for n in set(pressed))))
    return ",".join(f"{frame}:{mask:x}" for frame, mask in sorted(out, key=lambda e: e[0]))


def run(rom: Path, frames: int, *, library: Path | None = None, inputs: str = "", dumps: dict[int, Path] | None = None,
        pictures: dict[int, Path] | None = None, audio: Path | None = None, save: Path | None = None,
        record: tuple[int, int] | None = None, original=(), stall: int = 0, fill: int | None = None, timeout: float = 1800, log=print) -> Run:
    """Run the user's ROM for `frames` frames, with the matched C in `library` or (None) as the ROM alone. `record`:
    (a function's address, bit 0 set for Thumb; how many calls). `original`: functions of the library to leave to the ROM.
    `stall`: idle cycles added at the start of every frame, so a check can see what depends on exact timing. `fill`: a
    byte written over the locals each function of the ROM's own code makes room for, so a check can see what depends on
    memory the game never filled (a run with no library: the C's functions aren't watched)."""
    argv = [str(program(log)), str(Path(rom).resolve()), "--frames", str(int(frames))]
    with tempfile.TemporaryDirectory(prefix="decomp-gba-headless-") as tmp:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("DECOMP_GBA_", "RECOMP_"))}
        if library is not None:
            argv += ["--library", str(Path(library).resolve())]
            env.update(environment(Path(tmp), original))
        if inputs:
            argv += ["--input", keys(inputs)]
        if stall:
            argv += ["--stall", str(int(stall))]
        if fill is not None:
            argv += ["--fill", f"{fill:02x}"]
        for name, wanted in (("--dump", dumps), ("--picture", pictures)):
            for frame, path in sorted((wanted or {}).items()):
                argv += [name, f"{int(frame)}:{Path(path).resolve()}"]
        for name, path in (("--audio", audio), ("--save", save)):
            if path is not None:
                argv += [name, str(Path(path).resolve())]
        recorded = Path(tmp) / "calls.jsonl"
        if record is not None:
            env["DECOMP_GBA_RECORD"] = f"{record[0]:08x}"
            argv += ["--record", f"{record[0]:08x}:{int(record[1])}:{recorded}"]
        try:
            done = subprocess.run(limits.capped(argv), cwd=tmp, env=env, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise HeadlessError(f"The game didn't run {frames} frames in {timeout / 60:.0f} minutes, so it was stopped.") from None
        if done.returncode:
            raise HeadlessError(f"The game stopped: {(done.stderr or done.stdout).strip()[-1500:] or done.returncode}")
        from . import calls
        return Run(done.stdout + done.stderr,
                   [json.loads(line) for line in recorded.read_text().splitlines()] if recorded.is_file() else [],
                   calls(Path(tmp)))


@dataclass
class Replayed:
    """One replayed call: "ok", "waits" (for an interrupt), "stuck" (never returned), "stack" (returned with the stack
    moved) or "died" (the program stopped, `why`), what r0 and r1 held, the lowest stack pointer the ROM's code used, and
    the memory left: a dump, then the save if the game has one."""
    status: str
    r0: int = 0
    r1: int = 0
    low: int = 0
    memory: Path | None = None
    why: str = ""


def replay(rom: Path, calls: list[tuple], *, library: Path | None = None, only: int | None = None,
           timeout: float = 120, log=print) -> tuple[list[Replayed], dict[int, int]]:
    """Run each call of `calls`, [(pc, [r0..r14], cpsr, memory dump, where to write the memory left, phase)], in a
    machine of its own. With `library`, the function `only` runs from its C (every other function the ROM's code).
    Returns ([Replayed], how often each function's C ran)."""
    lines = ["\t".join([f"{pc:x}", *(f"{r:x}" for r in regs), f"{cpsr:x}", f"{phase:x}", str(Path(memory).resolve()),
                        str(Path(result).resolve())])  # (tabs: a project's folder may have spaces)
             for pc, regs, cpsr, memory, result, phase in calls]
    with tempfile.TemporaryDirectory(prefix="decomp-gba-replay-") as tmp:
        listing = Path(tmp) / "calls.txt"
        listing.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        argv = [str(program(log)), str(Path(rom).resolve()), "--replay", str(listing)]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("DECOMP_GBA_", "RECOMP_"))}
        if library is not None:
            argv += ["--library", str(Path(library).resolve())]
            env.update(environment(Path(tmp)))
            env["DECOMP_GBA_ONLY"] = f"{only:08x}" if only is not None else ""
        try:
            done = subprocess.run(limits.capped(argv), cwd=tmp, env=env, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=timeout)
            out, why, code = done.stdout, done.stderr, done.returncode
        except subprocess.TimeoutExpired as error:
            out, why, code = (error.stdout or b""), "it didn't return", 1
            out = out.decode("utf-8", "replace") if isinstance(out, bytes) else out
        found: list[Replayed] = []
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 6 and parts[0] == "call":
                found.append(Replayed(parts[2], int(parts[3], 16), int(parts[4], 16), int(parts[5], 16),
                                      Path(calls[int(parts[1])][4])))
        if len(found) < len(calls):
            lines = [x for x in why.splitlines() if x.strip() and "functions run from the project's C" not in x]
            why = lines[-1].strip() if lines else f"the player stopped ({code})"
            found += [Replayed("died", why=why[:300]) for _ in calls[len(found):]]
        from . import calls as counted
        return found, counted(Path(tmp))


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="python -m decompnet.consoles.gba.matched.headless")
    p.add_argument("rom", type=Path)
    p.add_argument("--frames", type=int, required=True)
    p.add_argument("--library", type=Path, help="the matched C (build/gba-matched/matched.*); without it, the ROM alone")
    p.add_argument("--input", default="", help="frame:BUTTON+BUTTON,frame:...")
    p.add_argument("--dump", action="append", default=[], metavar="FRAME:FILE")
    p.add_argument("--picture", action="append", default=[], metavar="FRAME:FILE")
    p.add_argument("--audio", type=Path)
    p.add_argument("--record", metavar="ADDRESS[:COUNT]", help="print a function's calls, a line of JSON each")
    a = p.parse_args(argv)

    def files(entries):
        return {int(frame): Path(path) for frame, _, path in (e.partition(":") for e in entries)}

    address, _, count = (a.record or "").partition(":")
    try:
        out = run(a.rom, a.frames, library=a.library, inputs=a.input, dumps=files(a.dump), pictures=files(a.picture),
                  audio=a.audio, record=(int(address, 16), int(count or 100)) if address else None)
    except HeadlessError as error:
        print(error, file=sys.stderr)
        return 1
    print(out.text.strip())
    for call in out.calls:
        print(json.dumps(call))
    for at, n in sorted(out.counts.items()):
        print(f"{at:08x} ran {n:,} times from C")
    return 0


if __name__ == "__main__":
    sys.exit(main())
