"""Recording a playthrough from a game played in a window of its own (the console's recompiler's, Console.recompiler
and Console.matched_build): the parts have `record_env`, `fresh_rom` and `read_recording`. Stop and closing the window
save it (port/wasm/play.py, adopt)."""
from __future__ import annotations

import tempfile
from pathlib import Path


def start(net, slug: str, part, rom: Path, request: dict) -> tuple[Path, dict, dict]:
    """(the ROM to play, what to add to the game's environment, what adopt keeps to save the recording)."""
    folder = Path(tempfile.mkdtemp(prefix=f"decomp-rec-{slug}-"))
    file = folder / "recording.log"
    meta = {"net": net, "playthrough_id": request["playthrough_id"], "name": request["name"], "extend": False,
            "start_vi": 0, "file": file, "dir": folder, "parse": part.read_recording}
    return part.fresh_rom(rom, folder), part.record_env(file), meta


def view(meta: dict) -> dict:
    return {"recording": {key: meta[key] for key in ("playthrough_id", "name", "extend")}}


def message(meta: dict) -> str:
    return (f" It is recording your buttons into \"{meta['name']}\", from a new game: close the window or press Stop to "
            "save it.")
