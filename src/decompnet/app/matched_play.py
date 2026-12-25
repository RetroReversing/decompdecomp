"""Play a game with its own matched C, the ROM's code running for every function without C: the build of a console that has
one of its own (Console.matched_build; GBA: consoles/gba/matched). The N64's is port/wasm.

Each Play builds what changed since the last one, from the project's matched functions as they are now. A function can
be switched back to the ROM's own code (`set_original`), to find the one whose C behaves differently: that takes no build,
only the next Play. The switches are the project's, in port/matched-original.json.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
from contextlib import contextmanager
from functools import partial
from pathlib import Path

from .. import toolchains
from ..network import IN_BUILD, NetworkError
from ..project import compiler_for
from . import recompile, recording
from .function_names import canonical_source
from .recompile import _wait_until_playing, build_turn

FILE = "port/matched-original.json"
_switches = threading.Lock()


def original(root: Path) -> set[str]:
    """The functions switched to the ROM's own code."""
    try:
        return set(json.loads((Path(root) / FILE).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def set_original(net, slug: str, name: str, on: bool) -> dict:
    """Run a function as the ROM's own code from the next Play (`on`), or from its C again."""
    proj = net.project_row(slug, sync=False)
    if not net.project_store(proj["id"]).all("SELECT 1 FROM functions WHERE project_id=? AND name=? LIMIT 1", proj["id"], name):
        raise NetworkError(f"This project has no function named {name}.")
    path = Path(proj["root"]) / FILE
    with _switches:
        names = original(proj["root"]) - {name} | ({name} if on else set())
        path.parent.mkdir(parents=True, exist_ok=True)
        pending = path.with_suffix(".pending")
        pending.write_text(json.dumps(sorted(names), indent=1), encoding="utf-8")
        pending.replace(path)
    return {"function": name, "original": on}


def _inputs(net, proj, console, attempts: dict[str, str] | None = None) -> dict:
    """What the build is made from: each matched function with the header it compiles with, and the project's names.
    `attempts`: {function: saved C that doesn't match} to put beside them (the native port checks each against the console)."""
    cfg, pid, kit = net.cfg(proj), proj["id"], console.matched_build
    rom = Path(proj["root"]) / cfg["rom"]["file"]
    if not rom.is_file():
        raise NetworkError(f"the game's ROM isn't at {rom} any more: import it again to play")
    image = rom.read_bytes()
    rows = net.project_store(pid).all(
        f"SELECT * FROM functions WHERE project_id=? AND {IN_BUILD} AND vram IS NOT NULL ORDER BY vram, id", pid)
    units = net._unit_contexts(pid)
    headers = net._contexts(pid, {*units, ""})
    modes: dict = {}
    for row in rows:
        mode = bool(console.function_meta(row).get("thumb"))
        modes[row["vram"]] = mode if modes.get(row["vram"], mode) == mode else "both"
    symbols = net.symbols(pid)

    def compiled(header: str, row):
        """The function as it was matched, for where the game keeps its own data (consoles/gba/matched/placed.py)."""
        result = net._compile(proj, header, row["matched_source"], row)
        if not result.ok:
            raise kit.lower.Refused("its C doesn't compile with its own compiler any more")
        return result.obj, symbols, net.reader(proj, row)

    functions, placed = [], {}
    for row in rows:
        matched = row["status"] == "matched" and row["matched_source"]
        source = row["matched_source"] if matched else (attempts or {}).get(row["name"])
        if not source:
            continue
        at, size = row["rom_offset"], row["size"] or len(row["target"] or b"")
        header = headers[net._effective_unit(row, units)]
        text = header["header"] if header else ""
        compiler = compiler_for(cfg, row["vram"], row)
        fn = {"name": row["name"], "vram": row["vram"], "size": size, "thumb": bool(console.function_meta(row).get("thumb")),
              "code": image[at:at + size] if at is not None else bytes(row["target"] or b""),
              "c": f"{text}\n{canonical_source(row, source)}\n",
              "convention": kit.abi.rule(compiler["toolchain"], compiler.get("flags") or [])}
        if matched:  # (an attempt's object doesn't match, so it says nothing about where the game keeps data)
            fn["matched"] = partial(compiled, text, row)
        others = placed.setdefault(row["vram"], [])
        if toolchains.get(compiler["toolchain"]).cplusplus:
            fn["why"] = "it is C++, which this build doesn't compile yet"
        elif others and (8 <= row["vram"] >> 24 < 14 or any(other["code"] == fn["code"] for other in others)):
            # overlays are told apart in RAM by the code that is there; anything else at one address can't be
            fn["why"] = "another function has the same code at the same address"
        if others and "why" not in fn:
            fn["copy"] = len(others)
            fn["id"] = f"{row['vram']:08x}_{len(others)}"
        others.append(fn)
        functions.append(fn)
    return {"rom": rom, "image": image, "rows": rows, "header": (headers.get("") or {"header": ""})["header"],
            "functions": functions, "total": len(rows), "address": symbols.resolve, "thumb": lambda at: modes.get(at & ~1)}


def _every(console, inputs: dict) -> list[dict]:
    """Every function of the game as the build counts it when the ROM's code runs it."""
    image = inputs["image"]
    out = []
    for row in inputs["rows"]:
        at, size = row["rom_offset"], row["size"] or len(row["target"] or b"")
        out.append({"name": row["name"], "vram": row["vram"], "thumb": bool(console.function_meta(row).get("thumb")),
                    "code": image[at:at + size] if at is not None else bytes(row["target"] or b"")})
    return out


def build(net, slug: str, log=print, stop=lambda: False, translated: Path | None = None) -> dict:
    """Bring the build up to date; returns its summary. The caller holds the folder (build_turn). `translated`: the folder
    of the ROM's translated code, to go under the C."""
    with net.progress.view():
        proj = net.project_row(slug, sync=False)
        console = net.console(proj)
        kit = console.matched_build
        if kit is None or not net.is_rom(proj):
            raise NetworkError(f"{console.name} has no build that plays your matched C this way.")
        inputs = _inputs(net, proj, console)
    if not inputs["functions"]:
        raise NetworkError("No function is matched yet, so there is no C to play. Choose the build recompiled from the ROM, "
                           "or match a function first.")
    progress = getattr(log, "progress", lambda value: None)

    def step(phase, done=None, total=None):
        progress({"phase": phase, "slug": slug, **({"done": done, "total": total} if total else {})})
        if not done:
            log(phase)

    try:
        return kit.build(inputs["functions"], inputs["total"], inputs["address"], inputs["thumb"], inputs["image"],
                         kit.folder(Path(proj["root"])), log, stop, step, translated=translated,
                         every=_every(console, inputs))
    except (kit.BuildError, toolchains.ToolchainError) as error:
        raise NetworkError(str(error)) from None


def play(net, slug: str, log=print, translated: bool = False, record: dict | None = None) -> dict:
    """Build what changed, then open the game in its own window. Stop, and one game per project, are Play's
    (port/wasm/play.py). `translated`: the ROM's code runs translated (the console's recompiler's work) under the C."""
    from ..port.wasm import play as games

    proj = net.project_row(slug, sync=False)
    kit = net.console(proj).matched_build
    if kit is None or not net.is_rom(proj):
        raise NetworkError("This game's console has no build that plays your matched C this way (ROADMAP.md).")
    root = Path(proj["root"])
    folder = kit.folder(root)
    cancel = getattr(log, "cancel_event", None) or threading.Event()
    with build_turn(folder, log, cancel.is_set, resource="matched build", slug=slug), \
            _translation(net, slug, proj, translated, log, cancel.is_set) as rom_code:
        summary = build(net, slug, log, cancel.is_set, rom_code)
        rom = root / net.cfg(proj)["rom"]["file"]
        toolchains.ensure(kit.TOOL, log=log)
        try:
            kit.offer_library(rom, folder, log, translated)
        except kit.BuildError as error:
            raise NetworkError(str(error)) from None
        link, extra, recorder = kit.play_rom(rom, folder), {}, None
        if record is not None:  # a new game on a blank save, which the recording's checks start from too
            link, extra, recorder = recording.start(net, slug, kit, rom, record)
        off = original(root)
        switched = [f["vram"] for f in summary["built"] if f["name"] in off]
        log("Starting the game")
        output = folder / "play.log"
        with open(output, "wb") as sink:
            proc = subprocess.Popen(kit.play_command(toolchains.binary(kit.TOOL), link), cwd=folder, stdout=sink,
                                    stderr=subprocess.STDOUT, env={**os.environ, **kit.environment(folder, switched), **extra})
        try:
            _wait_until_playing(proc, output, log, cancel)
            if not kit.loaded(output.read_text(encoding="utf-8", errors="replace")):
                raise NetworkError(f"The game started without your C: {kit.NAME} played a translation of its own instead. "
                                   "Remove the label files or patches you gave it for this game, then play again.")
        except BaseException:
            if proc.poll() is None:
                games.end(proc)
            raise
        games.adopt(slug, proc, recorder)
    ran = len(summary["built"]) - len(switched)
    rest = "the ROM's translated code" if translated else "the ROM"
    message = f"{ran:,} of the game's {summary['functions']:,} functions run from your C, the rest from {rest}."
    if recorder is not None:
        message += recording.message(recorder)
    log(f"Playing. {message}" + ("" if recorder is not None else f" The game's save is {link.with_suffix('.sav')}"))
    return {"native": True, "message": f"The game opened in its own window: {message} Closing it stops the game.",
            **(recording.view(recorder) if recorder is not None else {})}


@contextmanager
def _translation(net, slug, proj, wanted: bool, log, stop):
    """The folder of the ROM's translated code, recompiled first if it is missing or old, and kept as it is while the
    library is built from it; None when it isn't `wanted`."""
    recompiler = net.console(proj).recompiler
    if not wanted:
        yield None
        return
    with recompile.ready(net, slug, proj, recompiler, log, stop) as folder:
        yield folder / "out"


def summary(net, proj) -> dict | None:
    """The last build, counted for Port readiness (it never builds): None before the first."""
    kit = net.console(proj).matched_build
    saved = kit.load(Path(proj["root"])) if kit is not None else None
    if saved is None:
        return None
    off = original(proj["root"]) & {f["name"] for f in saved["built"]}
    ran = kit.calls(kit.folder(Path(proj["root"])))
    from_rom = kit.interpreted(kit.folder(Path(proj["root"])))
    return {"at": saved["at"], "functions": saved["functions"], "matched": saved["matched"], "built": len(saved["built"]),
            "original": len(off), "from_c": len(saved["built"]) - len(off), "refused": len(saved["refused"]),
            # the functions the last game ran as the ROM's own code (None: none was played)
            "rom_ran": None if from_rom is None else len(from_rom),
            "reached": sum(1 for f in saved["built"] if ran.get(f["vram"])) if ran else None}


def listing(net, slug: str) -> dict:
    """Every matched function of the last build: whether it runs from C, why not, and how often its C ran last time."""
    proj = net.project_row(slug, sync=False)
    kit = net.console(proj).matched_build
    saved = kit.load(Path(proj["root"])) if kit is not None else None
    if saved is None:
        raise NetworkError("The game hasn't been built from your matched C yet: press Play first.")
    off, ran = original(proj["root"]), kit.calls(kit.folder(Path(proj["root"])))
    from_rom = kit.interpreted(kit.folder(Path(proj["root"]))) or {}
    rows = ([{"name": f["name"], "c": True, "original": f["name"] in off, "why": "", "calls": ran.get(f["vram"])}
             for f in saved["built"]]
            + [{"name": f["name"], "c": False, "original": f["name"] in off, "why": f["why"], "calls": None}
               for f in saved["refused"]])
    for row in rows:
        row["rom_calls"] = from_rom.get(row["name"])
    # what has no matched C at all, and the last game ran: what still stands between it and a port without the ROM's code
    listed = {row["name"] for row in rows}
    rows += [{"name": name, "c": False, "original": False, "why": "no matched C yet", "calls": None, "rom_calls": count}
             for name, count in from_rom.items() if name not in listed]
    return {"functions": rows}
