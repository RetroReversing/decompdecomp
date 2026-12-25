"""gba-recomp: the game's own instructions as C, compiled into a library this computer runs, to play the game before
its decomp is done and to check the split (docs/PORTING.md, "GBA: gba-recomp"). The GBA's `Console.recompiler` part.

gba-recomp (JRickey, MIT or Apache-2.0, pinned in toolchains.toml as its release's own command line) finds a game's
code by running it for a while, and otherwise from a label file: each function's address, end and ARM/Thumb mode. The
project's split is that file (`labels`), so code the game reaches only late is translated too. It writes C, compiles
it with this computer's C compiler and links one library, all in the project's build/gba-recomp folder (derived from
the ROM: kept out of git).

- `recompile` builds it, counts the split's functions whose entry was translated, then runs the game twice with the
  same buttons, translated and interpreted, and compares the last frame (gba-recomp's own `verify`). The summary
  (recomp.json) is what Port readiness shows.
- `play_command` opens the game in gba-recomp's window with that library. The console's BIOS isn't needed: gba-recomp
  has replacements for its calls.

It translates the ROM, not the project's C: a matched function plays the same either way, and changed C isn't in it.
The functions it reached that the split doesn't list (`found`, as N64Recomp's) are worked out in discover.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from ... import limits
from . import discover
from .recording import fresh_rom, read_recording, record_env  # noqa: F401  (a game played here can be recorded)

NAME = "gba-recomp"
TOOL = "gba-recomp"
ETA = "a few minutes"
ABOUT = ("Run gba-recomp to translate the ROM's instructions to C, starting from every function in the split, and compile "
         "it for this computer. It then plays the start of the game translated and interpreted, and compares the picture. "
         "Functions with no code at their address are listed: check their boundaries. Functions it reaches that the "
         "split doesn't list can be reviewed and added.")
# what the Porting tab's picker shows (port/readiness.py, build_modes); Play asks for it by this id
RUNTIME = "gba-recomp"
MODE = "recompiled"
MODE_NAME = "Recompiled from the ROM"
MODE_SUMMARY = ("Translates the game's own instructions, so it plays before the decomp is done. Your matched or edited C "
                "isn't in it.")
RUNTIME_SUMMARY = "Graphics, sound, saves and controllers in a window of its own. No BIOS file needed."

CHECK_FRAMES = 600  # ten seconds of play, past most games' logos
CACHE_REV = "t5"  # TRANSLATION_REV of the pinned release: the folder its Play looks in for a translation
MEMORY_PER_COMPILE = 2 << 30  # one 16 MB C file at -O1

PROGRESS = re.compile(r"(\d{1,3})%\s+(.*)")
BLOCK = re.compile(r"\{ 0x([0-9a-f]{8})u, b_")
STATS = re.compile(r"native_blocks: (\d+) fallback_steps: (\d+)")


class RecompError(RuntimeError):
    pass


def folder(root: Path) -> Path:
    return Path(root) / "build" / "gba-recomp"


def library(out: Path) -> Path:
    """The library gba-recomp links: named after the ROM file, which is always passed as rom.gba."""
    ext = {"darwin": "dylib", "win32": "dll"}.get(sys.platform, "so")
    return Path(out) / "out" / f"rom.{ext}"


def load(root: Path) -> dict | None:
    """The last run's summary for a project folder, or None."""
    try:
        return json.loads((folder(root) / "recomp.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def needs_recompile(summary: dict, cfg: dict, root: Path) -> bool:
    """Whether Play has to translate again: the library is gone, or was made from another ROM or by another release."""
    rom = Path(root) / cfg["rom"]["file"]
    return (not library(folder(root)).is_file() or summary.get("cache_rev") != CACHE_REV
            or summary.get("image_sha1") != hashlib.sha1(rom.read_bytes()).hexdigest())


def labels(rom: bytes, functions: list[dict]) -> str:
    """The split as gba-recomp's label file (its docs/labels.md, version 2). It holds addresses and names only."""
    out = ['format = "gba-labels"', "version = 2", "", "[image]", f'sha256 = "{hashlib.sha256(rom).hexdigest()}"']
    for f in sorted(functions, key=lambda f: f["vram"]):
        out += ["", "[[functions]]", f"name = {json.dumps(f['name'])}", f"address = 0x{f['vram']:08X}",
                f"end = 0x{f['vram'] + f['size']:08X}", f'mode = "{"thumb" if f["thumb"] else "arm"}"']
    return "\n".join(out) + "\n"


def _jobs() -> int:
    """Compiles at once: half the processors and what the memory cap holds, since each takes a 16 MB file."""
    return max(1, min((os.cpu_count() or 2) // 2, limits.default_cap() // MEMORY_PER_COMPILE))


def _run(argv: list[str], cwd: Path, log, stop, *, env=None, timeout: float = 3600) -> tuple[int, str]:
    """Run gba-recomp, following its progress bar (redrawn on one line with \\r); Stop ends it and its compilers."""
    if os.name != "nt":
        argv = ["nice", "-n", "10", *argv]  # (minutes of every core otherwise: the app and its helpers go first)
    proc = subprocess.Popen(limits.capped(argv), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            env={**os.environ, **(env or {})}, start_new_session=os.name != "nt",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    limits.attach_job(proc)
    chunks: queue.Queue = queue.Queue()

    def read():
        while data := proc.stdout.read1(65536):
            chunks.put(data)
        chunks.put(None)

    threading.Thread(target=read, daemon=True, name="gba-recomp-output").start()
    progress = getattr(log, "progress", lambda value: None)
    lines, rest, last, started = [], b"", None, time.monotonic()
    try:
        while True:
            if stop():
                raise RecompError("Stopped.")
            if time.monotonic() - started > timeout:
                raise RecompError(f"gba-recomp didn't finish in {timeout / 60:.0f} minutes, so it was stopped.")
            try:
                data = chunks.get(timeout=0.2)
            except queue.Empty:
                continue
            *whole, rest = re.split(rb"[\r\n]+", rest + (data or b"\n"))
            for raw in whole:
                line = raw.decode("utf-8", "replace").replace("\x1b[K", "").strip()
                if m := PROGRESS.search(line):
                    if m.groups() != last:
                        last = m.groups()
                        progress({"phase": m[2], "done": min(int(m[1]), 100), "total": 100})
                elif line:
                    lines.append(line)
            if data is None:
                return proc.wait(timeout=30), "\n".join(lines)
    finally:
        limits.stop_group(proc)  # (nothing left to stop after an ordinary end)


def _failure(code: int, text: str) -> str:
    if code < 0 or code >= 128:
        why = "crashed" + ("" if shutil.which("cc") or shutil.which("clang") or shutil.which("gcc") else
                           ": it found no C compiler and its built-in one failed")
    else:
        why = "failed"
    hint = {"darwin": "Xcode Command Line Tools (`xcode-select --install`)",
            "win32": "a C compiler (clang or gcc) on the PATH"}.get(
                sys.platform, "a C compiler (on Debian or Ubuntu: `sudo apt install gcc`)")
    return f"gba-recomp {why}. It compiles the game with {hint}.\n{text[-2000:]}"


def translated(out: Path) -> set[int]:
    """The address of every translated block, its lowest bit set for Thumb: the table that ends the last C file."""
    files = sorted((Path(out) / "out").glob("rom.*.c"), key=lambda f: int(f.name.split(".")[1]))
    return {int(m, 16) for m in BLOCK.findall(files[-1].read_text(encoding="utf-8"))} if files else set()


def check(program: Path, rom: Path, out: Path, log, stop) -> dict:
    """Play the start of the game translated and interpreted, with the same buttons, and compare the last frame.
    A difference is a result, not a failed run: the game may still be playable."""
    frames = ["--frames", str(CHECK_FRAMES)]
    code, text = _run([str(program), "verify", str(rom), "--reuse", *frames], out, log, stop, timeout=900)
    result = {"frames": CHECK_FRAMES, "match": True if "verify MATCH" in text else
              False if "verify MISMATCH" in text else None}
    if result["match"] is None:
        result["error"] = (text.splitlines() or [f"ended with code {code}"])[-1]
        return result
    _, text = _run([str(program), "runc", str(rom), *frames], out, log, stop, timeout=900)
    if m := STATS.search(text):
        result.update(native_blocks=int(m[1]), fallback_steps=int(m[2]))
    return result


def recompile(program: Path, rom_path: Path, segments: list[dict], functions: list[dict], out: Path, log=print,
              stop=lambda: False) -> dict:
    """Translate and compile the ROM into `out` and check it; returns (and writes to recomp.json) its summary."""
    rom_path, out = Path(rom_path).resolve(), Path(out).resolve()
    rom = rom_path.read_bytes()
    usable = [f for f in functions if f["size"] > 0 and 0x08000000 <= f["vram"] < 0x08000000 + len(rom)]
    out.mkdir(parents=True, exist_ok=True)
    (out / "recomp.json").unlink(missing_ok=True)  # an interrupted run leaves no summary
    try:
        shutil.rmtree(out / "out", ignore_errors=False)
    except FileNotFoundError:
        pass
    except OSError as error:  # (Windows keeps a running game's library locked)
        raise RecompError(f"The last translation can't be replaced: stop the game first. ({error})") from None
    (out / "labels.toml").write_text(labels(rom, usable), encoding="utf-8")
    log(f"gba-recomp: translating the ROM from the split's {len(usable):,} functions")
    # --ram: a short interpreted run first, for the code the game copies to RAM, which no ROM address names
    code, text = _run([str(program), "build", str(rom_path), "--ram", "--labels", str(out / "labels.toml")], out, log,
                      stop, env={"RECOMP_KEEP_C": "1", "RECOMP_JOBS": str(_jobs())})
    if code or not library(out).is_file():
        raise RecompError(_failure(code, text))
    keys = translated(out)
    refused = [{"name": f["name"], "why": "no code read at its address"} for f in usable
               if f["vram"] | int(f["thumb"]) not in keys]
    log("comparing the translated game with the interpreted one")
    checked = check(program, rom_path, out, log, stop)
    summary = {"at": time.time(), "cache_rev": CACHE_REV, "image_sha1": hashlib.sha1(rom).hexdigest(),
               "functions": len(usable), "found": discover.discover(rom, functions, keys),
               "ram_blocks": discover.ram_blocks(keys), "succeeded": len(usable) - len(refused), "refused": refused,
               "runtime": [], "errors": [], "error_count": 0, "blocks": len(keys), "check": checked,
               "files": len(list((out / "out").glob("rom.*.c"))), "folder": str(out)}
    pending = out / "recomp.json.pending"
    pending.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    pending.replace(out / "recomp.json")
    log(f"gba-recomp: {summary['succeeded']:,} of {len(usable):,} functions translated, {len(keys):,} blocks in all; "
        + describe_check(checked))
    if summary["found"]:
        log(f"gba-recomp reached {len(summary['found']):,} functions the split doesn't list")
    return summary


def describe_check(checked: dict) -> str:
    if checked["match"] is None:
        return f"the comparison didn't finish: {checked['error']}"
    text = (f"after {checked['frames']} frames the picture is " + ("the same as" if checked["match"] else "different from")
            + " the interpreted game's")
    steps = checked.get("fallback_steps")
    return text if steps is None else text + (f", with {steps:,} instructions still interpreted" if steps else
                                              ", with nothing interpreted")


def cache_folder() -> Path:
    """Where gba-recomp's Play looks for a game's translation (the Rust `dirs` crate's cache folder)."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "gba-recomp" / CACHE_REV


def offer_library(rom: Path, out: Path, log=print) -> None:
    """Put the project's translation where Play looks for one, or it would spend minutes making its own, without the
    split. A link, so the game's library stays in the project's folder (a copy on Windows, where links need rights).
    A translation the user's own gba-recomp made is left alone, and played."""
    cache = cache_folder()
    cache.mkdir(parents=True, exist_ok=True)
    built = library(out).resolve()
    place = cache / f"{hashlib.sha256(Path(rom).read_bytes()).hexdigest()}{built.suffix}"
    mark = place.with_name(place.name + ".decompdecomp")  # says a copy is ours to replace
    if place.exists() and not place.is_symlink() and not mark.exists():
        log(f"playing the translation your own gba-recomp made ({place})")
        return
    place.unlink(missing_ok=True)
    try:
        place.symlink_to(built)
    except OSError:
        shutil.copyfile(built, place)
        mark.touch()


def play_command(program: Path, rom: Path) -> list[str]:
    """--status: it says `STATUS playing` once its window is up. --no-bios: without it, a BIOS the user gave their
    own gba-recomp would ask for another translation than the one made here."""
    return [str(program), "play", str(rom), "--status", "--no-bios"]
