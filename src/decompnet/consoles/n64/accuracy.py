"""Check pictures, state and sound for the N64 (app/picture_check.py, state_check.py, sound_check.py): the
`Console.accuracy` part.

The two sides are the reversing emulator running the user's ROM and the project's port (port/wasm), run through the
same controller script by port/frame_compare.py. The app's modules keep the jobs, results and summaries.
"""

from __future__ import annotations

import shutil
import threading
from pathlib import Path

OURS, REFERENCE = "the port", "the console"  # what results call the two sides
ABOUT = None  # the Porting tab's own texts are the N64's


def missing(console) -> str | None:
    """Why the checks can't run on this computer, or None."""
    if console.emulator.installed() is None:
        return "The reversing emulator isn't installed: install mupenRE under Compilers & tools → Tools."
    return None


def in_ram(address: int) -> bool:
    """Whether a dump holds this address: KSEG0's 8 MB."""
    return 0x80000000 <= address < 0x80800000


def _port(net, slug: str, proj, log):
    """(repository, config, the port's ROM, the console's ROM, the built program)."""
    from ...app.analysis_image import original_path
    from ...port.wasm import build, play

    repo, cfg, rom = play.game(net, slug)
    console_rom = original_path(proj, cfg)
    program = build.build(repo, console=cfg.get("platform", "n64"), log=log, **play.inputs(net, slug, log))
    return repo, cfg, rom, console_rom, program


def pictures(net, slug: str, proj, console, out: Path, *, tasks: int, inputs: str, tolerance: int, pace: bool,
             lockstep: bool, dev_boot: bool, log, stop: threading.Event, report) -> list[dict]:
    """Both sides' pictures at chosen graphics tasks, drawn by the port's renderer and compared."""
    from ...app import picture_check
    from ...port import dev_boot as recipe
    from ...port import frame_compare

    report({"phase": "Building the port", "step": 1, "steps": 3})
    repo, _, rom, console_rom, program = _port(net, slug, proj, log)
    chosen = picture_check.points(tasks)
    started = recipe.for_checks(net, slug, out / "work") if dev_boot else None  # (the dev boot: both sides start in its state)
    seeds_at = None
    if (name := picture_check.seeding_function(repo)) is not None:
        with net.progress.view():
            row = net.project_store(proj["id"]).one("SELECT vram FROM functions WHERE project_id=? AND name=?", proj["id"], name)
        if row is not None and row["vram"]:
            seeds_at = int(row["vram"]) & 0xFFFFFFFF
            log(f"the console's seeds for {name} (0x{seeds_at:08X}) are replayed in the port")
    work = out / "work"

    def progress(text: str, done: int, total: int) -> None:
        log(text)
        report({"phase": text, "step": 2, "steps": 3, "done": done, "total": total})

    try:
        return frame_compare.compare_run(program, rom, chosen, inputs.strip(), work, out, tolerance=int(tolerance),
                                         pace=pace, seeds_at=seeds_at, stop=stop.is_set, progress=progress,
                                         console_rom=console_rom, lockstep=bool(lockstep), dev_boot=started)
    finally:
        shutil.rmtree(work, ignore_errors=True)  # the RAM dumps: 8 MB each


def state(net, slug: str, proj, console, out: Path, *, tasks: int, inputs: str, regions, dev_boot: bool, log,
          stop: threading.Event, report) -> dict:
    """The regions read from both sides' RAM at the chosen frames: {console, port: {frame: values}, moments}."""
    from ...app import state_check
    from ...port import dev_boot as recipe
    from ...port import frame_compare, state_log

    work = out / "work"
    report({"phase": "Building the port", "step": 1, "steps": 3})
    _, _, rom, console_rom, program = _port(net, slug, proj, log)
    chosen = state_check.points(tasks)
    started = recipe.for_checks(net, slug, work) if dev_boot else None  # both sides start in the dev boot's state

    def progress(text: str, done: int, total: int) -> None:
        log(text)
        report({"phase": text, "step": 2, "steps": 3, "done": done, "total": total})

    try:
        _, theirs, ours = frame_compare.run_both(program, rom, chosen, inputs.strip(), work, stop=stop.is_set, progress=progress,
                                                 console_rom=console_rom, build_renderer=False, dev_boot=started)
        return {"console": {n: state_log.capture(p.read_bytes(), regions) for n, p in theirs.items() if n in chosen},
                "port": {n: state_log.capture(p.read_bytes(), regions) for n, p in ours.items()}, "moments": len(chosen)}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def sound(net, slug: str, proj, console, out: Path, *, tasks: int, inputs: str, align: bool, dev_boot: bool, log,
          stop: threading.Event, report) -> dict:
    """Both sides' sound, compared: {tracks: [console, port], result (port/sound_compare.compare), vi_hz}."""
    from ...app import sound_check
    from ...network import NetworkError
    from ...port import dev_boot as recipe
    from ...port import frame_compare
    from ...port import sound_compare as sc

    work = out / "work"
    report({"phase": "Building the port", "step": 1, "steps": 3})
    _, _, rom, console_rom, program = _port(net, slug, proj, log)
    work.mkdir(parents=True, exist_ok=True)
    logs = (work / "console.snd", work / "port.snd")
    started = recipe.for_checks(net, slug, work) if dev_boot else None  # both sides start in the dev boot's state

    def progress(text: str, done: int, total: int) -> None:
        log(text)
        report({"phase": text, "step": 2, "steps": 3, "done": done, "total": total})

    try:
        frame_compare.run_both(program, rom, sound_check.points(tasks), inputs.strip(), work, stop=stop.is_set,
                               progress=progress, console_rom=console_rom, build_renderer=False, sound=logs,
                               dev_boot=started)
        if stop.is_set():
            raise NetworkError("Stopped: no sound was kept for this run.")
        report({"phase": "Comparing the sound", "step": 3, "steps": 3})
        vi_hz = frame_compare.retraces_per_second(rom)
        heard = (sc.read_log(logs[0]), sc.read_log(logs[1]))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if not heard[1]:
        raise NetworkError("The port played no sound in this run: it never handed its audio interface a buffer. Run it again, "
                           "or give a controller script that gets the game as far as its sound.")
    if not heard[0]:
        raise NetworkError("The console played no sound in this run: run a longer script that reaches the game's sound.")
    until = min(heard[0][-1].vi, heard[1][-1].vi) / vi_hz  # the shorter run's end: the console is run on past the port's
    tracks = [sc.timeline(h, vi_hz, until) for h in heard]
    result = sc.compare(tracks[0], tracks[1], align=align)
    if result["onset"]["applied"]:  # the port's track as compare lined it up, so a clip matches its window
        tracks[1] = sc.shifted(tracks[1], -result["onset"]["offset"])
    return {"tracks": tracks, "result": result, "vi_hz": vi_hz}
