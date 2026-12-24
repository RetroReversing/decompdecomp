"""A project's C compiled for this computer itself, with a hardware layer for the console around it: the port of a console that has
one of its own (Console.native_port; GBA: consoles/gba/native). The N64's direct port is port/pc_compile.py and port/pc_link.py.

`check` is Compile for PC: which functions don't compile for 64-bit, and what still has no C or no place, for Port readiness. When nothing
is missing it links the game too. `play` does the same, then opens the game in its window.
"""
from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path

from .. import toolchains
from ..network import NetworkError
from .matched_play import _inputs
from .recompile import _wait_until_playing, build_turn


def _kit(net, proj):
    kit = net.console(proj).native_port
    if kit is None or not net.is_rom(proj):
        raise NetworkError(f"{net.console(proj).name} has no native port of its own yet (ROADMAP.md).")
    return kit


def _project(net, proj, kit):
    """Everything the port is made from: every function, with its C where it's matched, and the C written for the port."""
    inputs = _inputs(net, proj, net.console(proj))
    root, image = Path(proj["root"]), inputs["image"]
    in_c = {f["name"]: f for f in inputs["functions"]}
    functions = []
    for row in inputs["rows"]:
        at, size = row["rom_offset"], row["size"] or len(row["target"] or b"")
        if in_c.get(row["name"], {}).get("copy"):  # overlays the matched build tells apart; this port can't yet
            in_c[row["name"]]["why"] = "another function is loaded at the same address"
        functions.append({"name": row["name"], "vram": row["vram"], "size": size, "thumb": bool(inputs["thumb"](row["vram"])),
                          "code": image[at:at + size] if at is not None else bytes(row["target"] or b""), "status": row["status"],
                          **{k: v for k, v in in_c.get(row["name"], {}).items() if k in ("c", "why")}})
    extra = {p.name: f"{inputs['header']}\n{p.read_text(encoding='utf-8')}\n" for p in sorted((root / kit.OWN_C).glob("*.c"))}
    symbols = net.symbols(proj["id"])
    return kit.Project(functions, extra, symbols.resolve, symbols.next_after, image)


def _build(net, slug: str, log, stop, window: bool) -> dict:
    with net.progress.view():
        proj = net.project_row(slug, sync=False)
        kit = _kit(net, proj)
        project = _project(net, proj, kit)
    progress = getattr(log, "progress", lambda value: None)

    def step(phase, done=None, total=None):
        progress({"phase": phase, "slug": slug, **({"done": done, "total": total} if total else {})})
        if not done:
            log(phase)

    try:
        return kit.build(project, kit.folder(Path(proj["root"])), window=window, log=log, stop=stop, step=step)
    except (kit.BuildError, toolchains.ToolchainError) as error:
        raise NetworkError(str(error)) from None


def _turn(net, slug: str, log):
    proj = net.project_row(slug, sync=False)
    cancel = getattr(log, "cancel_event", None) or threading.Event()
    folder = _kit(net, proj).folder(Path(proj["root"]))
    return folder, cancel, build_turn(folder, log, cancel.is_set, resource="native port", slug=slug)


def _missing(link: dict) -> str:
    return "; ".join(f"{g['symbols']:,} {g['about']}" for g in link["groups"]) or link["missing"][0]["why"]


def check(net, slug: str, log=print) -> dict:
    """Compile all of the C for this computer and list what is missing; link the game when nothing is."""
    _, cancel, turn = _turn(net, slug, log)
    with turn:
        kit = _kit(net, net.project_row(slug, sync=False))
        result = _build(net, slug, log, cancel.is_set, window=kit.refusal() is None)
    pc, link = result["pc"], result["link"]
    message = f"{pc['ok']:,} of {pc['total']:,} functions compile for 64-bit. "
    message += (f"It can't link yet: {_missing(link)}." if link["undefined"] else "Everything the game reaches is there"
                + (": it can be played." if result["linked"] else f". {kit.refusal()}"))
    log(message)
    return {"message": message, "ok": pc["ok"], "failed": pc["failed"], "undefined": link["undefined"], "linked": result["linked"]}


def play(net, slug: str, log=print) -> dict:
    """Build what changed, then open the game in its own window. Stop, and one game per project, are Play's (port/wasm/play.py)."""
    from ..port.wasm import play as games

    proj = net.project_row(slug, sync=False)
    kit, root = _kit(net, proj), Path(proj["root"])
    if why := kit.refusal():
        raise NetworkError(why)
    folder, cancel, turn = _turn(net, slug, log)
    with turn:
        result = _build(net, slug, log, cancel.is_set, window=True)
        if not result["linked"]:
            raise NetworkError(f"The game can't be linked for this computer yet: {_missing(result['link'])}. Compile for PC lists each.")
        rom = root / net.cfg(proj)["rom"]["file"]
        log("Starting the game")
        output = folder / "play.log"
        with open(output, "wb") as sink:
            proc = subprocess.Popen(kit.play_command(folder, rom), cwd=folder, stdout=sink, stderr=subprocess.STDOUT, env=dict(os.environ))
        try:
            _wait_until_playing(proc, output, log, cancel)
        except BaseException:
            if proc.poll() is None:
                games.end(proc)
            raise
        games.adopt(slug, proc)
    log(f"Playing. The game's save is {kit.save(folder, rom)}")
    return {"native": True, "message": "The game opened in its own window, running as a program of this computer. Closing it stops the game."}


def summary(net, proj) -> dict | None:
    """The last check's report for Port readiness (it never builds): None before the first."""
    kit = net.console(proj).native_port
    return kit.load(Path(proj["root"])) if kit is not None and net.is_rom(proj) else None
