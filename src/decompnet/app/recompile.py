"""Recompile: the game's own instructions as C, by the console's static recompiler (Console.recompiler; N64:
consoles/n64/recomp.py, N64Recomp; GBA: consoles/gba/recomp.py, gba-recomp), from the project's split and the user's ROM (docs/N64RECOMP.md, phase 0).

The Porting tab's Recompile button runs it as a job; Port readiness shows its last summary. The output is derived from
the ROM, so it goes in the project's build folder, which git ignores.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .. import toolchains
from ..network import IN_BUILD, NetworkError
from ..writer_gate import WriterGate
from . import recording


@contextmanager
def build_turn(folder, log, stop=lambda: False, *, resource="recompiled output", slug=""):
    """Keep the generated directory stable until its writer or reader is done."""
    folder = Path(folder).resolve()
    folder.parent.mkdir(parents=True, exist_ok=True)
    cancel_event = getattr(log, "cancel_event", None)
    check_cancel = getattr(log, "check_cancel", lambda: None)
    waiting = False
    progress = getattr(log, "progress", lambda value: None)

    def check():
        check_cancel()
        if stop() or (cancel_event is not None and cancel_event.is_set()):
            raise NetworkError("Stopped.")

    def wait():
        nonlocal waiting
        check()
        if not waiting:
            waiting = True
            phase = f"Waiting for another job using this game's {resource}"
            log(phase)
            progress(dict(phase=phase, slug=slug))

    check()
    with WriterGate(folder).hold(wait=wait):
        check()
        if waiting:
            progress(dict(phase=f"Preparing {resource}", slug=slug))
        yield


def run(net, slug: str, log=print) -> dict:
    proj = net.project_row(slug, sync=False)
    recompiler = net.console(proj).recompiler
    if recompiler is None:
        return _run(net, slug, log)
    if not net.is_rom(proj):
        return _run(net, slug, log)
    with build_turn(recompiler.folder(Path(proj["root"])), log, slug=slug):
        return _run(net, slug, log)


@contextmanager
def ready(net, slug, proj, recompiler, log, stop=lambda: False):
    """Build once on demand, then keep the result stable while the caller reads it."""
    root = Path(proj["root"])
    folder = recompiler.folder(root)
    with build_turn(folder, log, stop, slug=slug):
        saved = recompiler.load(root)
        needs_recompile = getattr(recompiler, "needs_recompile", None)
        if saved is None or (needs_recompile and needs_recompile(saved, net.cfg(proj), root)):
            log(f"Recompiling the game with {getattr(recompiler, 'NAME', 'its static recompiler')}")
            _run(net, slug, log, stop)
        yield folder


def _run(net, slug: str, log, stop=lambda: False) -> dict:
    with net.progress.view():
        proj = net.project_row(slug)
        console = net.console(proj)
        rows = net.project_store(proj["id"]).all(
            f"SELECT name, vram, rom_offset, size, meta, asm FROM functions WHERE project_id=? AND {IN_BUILD} "
            "AND vram IS NOT NULL AND rom_offset IS NOT NULL", proj["id"])
    if console.recompiler is None:
        raise NetworkError(f"{console.name} has no static recompiler in decompdecomp yet (ROADMAP.md): Recompile "
                           "works on N64 and GBA games for now")
    if not net.is_rom(proj):
        raise NetworkError("Recompile reads projects imported from a ROM: this one has no ROM to recompile")
    cfg = net.cfg(proj)
    root = Path(proj["root"])
    rom = root / cfg["rom"]["file"]
    if not rom.is_file():
        raise NetworkError(f"the game's ROM isn't at {rom} any more: import it again to recompile it")
    tool = console.recompiler.TOOL
    toolchains.ensure(tool, log=log)
    functions = [{"name": r["name"], "vram": r["vram"], "rom": r["rom_offset"], "size": r["size"] or 0,
                  "thumb": console.function_meta(r).get("thumb", False)} for r in rows]
    cancel = getattr(log, "cancel_event", None) or threading.Event()
    try:
        return console.recompiler.recompile(toolchains.binary(tool), rom, cfg.get("segments") or [], functions,
                                            console.recompiler.folder(root), log, lambda: stop() or cancel.is_set())
    except console.recompiler.RecompError as error:
        raise NetworkError(str(error)) from None


def summary(net, proj) -> dict | None:
    """The last Recompile's summary for Port readiness (it never runs one), or None."""
    recompiler = net.console(proj).recompiler
    return recompiler.load(Path(proj["root"])) if recompiler is not None else None


def about(console) -> dict | None:
    """What the Porting tab says of a console's recompiler: its name, what running it does, how long, and whether it
    plays the game itself."""
    recompiler = console.recompiler
    if recompiler is None:
        return None
    return {"name": recompiler.NAME, "about": recompiler.ABOUT, "eta": recompiler.ETA, "plays": bool(recompiler.RUNTIME)}


PLAY_SILENCE = 120  # seconds a starting game may say nothing before it's given up


def play(net, slug: str, log=print, record: dict | None = None) -> dict:
    """Play the recompiled game in its recompiler's own window (Console.recompiler.RUNTIME), translating it first when
    that wasn't done. Stop, and one game per project, are Play's (port/wasm/play.py)."""
    from ..port.wasm import play as games

    proj = net.project_row(slug, sync=False)
    recompiler = net.console(proj).recompiler
    if not net.is_rom(proj) or recompiler is None or not recompiler.RUNTIME:
        raise NetworkError("This game's console has no recompiled build to play yet (ROADMAP.md).")
    cfg = net.cfg(proj)
    rom = Path(proj["root"]) / cfg["rom"]["file"]
    if not rom.is_file():
        raise NetworkError(f"the game's ROM isn't at {rom} any more: import it again to play")
    toolchains.ensure(recompiler.TOOL, log=log)
    cancel = getattr(log, "cancel_event", None) or threading.Event()
    with ready(net, slug, proj, recompiler, log, cancel.is_set) as folder:
        recompiler.offer_library(rom, folder, log)
        game, extra, recorder = rom, {}, None
        if record is not None:
            game, extra, recorder = recording.start(net, slug, recompiler, rom, record)
        log("Starting the game")
        output = folder / "play.log"
        with open(output, "wb") as sink:
            proc = subprocess.Popen(recompiler.play_command(toolchains.binary(recompiler.TOOL), game),
                                    cwd=folder, stdout=sink, stderr=subprocess.STDOUT, env={**os.environ, **extra})
        try:
            _wait_until_playing(proc, output, log, cancel)
        except BaseException:
            if proc.poll() is None:
                games.end(proc)
            raise
        games.adopt(slug, proc, recorder)
    log("Playing." + recording.message(recorder) if recorder is not None
        else f"Playing. The game's save is {rom.with_suffix('.sav')}")
    return {"native": True, "message": f"The game opened in {recompiler.NAME}'s window. Closing it stops the game."
            + (recording.message(recorder) if recorder is not None else ""),
            **(recording.view(recorder) if recorder is not None else {})}


def _wait_until_playing(proc, output: Path, log, cancel) -> None:
    """Follow what the starting game writes until its window is up."""
    progress = getattr(log, "progress", lambda value: None)
    seen, spoke = 0, time.monotonic()
    while True:
        if cancel.is_set():
            raise NetworkError("Stopped.")
        ended = proc.poll() is not None  # (before reading, so its last words are read)
        text = output.read_text(encoding="utf-8", errors="replace")
        if len(text) > seen:
            seen, spoke = len(text), time.monotonic()
        status = [line[7:] for line in text.splitlines() if line.startswith("STATUS ")]
        if "playing" in status:
            return
        if status and status[-1].startswith("building "):  # it had no use for our translation and makes its own
            done, _, phase = status[-1][9:].partition(" ")
            if done.isdigit():
                progress(dict(phase=phase or "Translating the game", done=int(done), total=100))
        if ended or time.monotonic() - spoke > PLAY_SILENCE:
            why = "\n".join(line for line in text.splitlines() if not line.startswith("STATUS "))[-1500:]
            raise NetworkError(f"The game didn't start. {why or 'It said nothing.'}")
        time.sleep(0.1)
