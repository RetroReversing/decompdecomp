"""The project's hardware values (held_values.py), as the Porting tab reads and saves them."""
from __future__ import annotations

from pathlib import Path

from .. import held_values
from ..network import NetworkError


def _parts(net, slug: str):
    proj = net.project_row(slug, sync=False)
    emulator = net.console(proj).emulator
    return proj, emulator if getattr(emulator, "HELD_RANGES", ()) and net.is_rom(proj) else None


def view(net, slug: str) -> dict:
    """What runs hold now, where it comes from ("yours", "automatic" or "none") and what is recognised."""
    proj, emulator = _parts(net, slug)
    if emulator is None:
        return {"available": False}
    rom = net.cfg(proj)["rom"]
    root = Path(proj["root"])
    found = held_values.automatic(root / (rom.get("program") or rom["file"]), emulator)
    own = held_values.saved(root, emulator.HELD_RANGES)
    return {"available": True, "values": found if own is None else own, "automatic": found,
            "source": "yours" if own is not None else "automatic" if found else "none",
            "ranges": [{"start": f"0x{a:08X}", "end": f"0x{b - 1:08X}", "name": name} for a, b, name in emulator.HELD_RANGES]}


def change(net, slug: str, data: dict) -> dict:
    """{"values": [...]} saves the user's own (an empty list: hold nothing); {"reset": true} goes back to automatic."""
    proj, emulator = _parts(net, slug)
    if emulator is None:
        raise NetworkError("This project has no reversing emulator to hold values in.")
    if data.get("reset"):
        held_values.forget(proj["root"])
    else:
        held_values.save(proj["root"], held_values.parse(data.get("values"), emulator.HELD_RANGES))
    return view(net, slug)
