"""Which source unit code belongs to, when a function near it has a private one.

A function's `unit` is normally its segment or source file. Source preparation, an exact match with a donor's
declarations and a room's verified match give one function a unit of its own, which only names the header that function
compiles against. It says nothing about the code around it, so a function split off or added next to it must not
inherit it: a GBA game's 656-byte mixer routine, added by naming its caller, took the caller's private unit, and
joining it with its other half (in the segment's unit) was refused."""

from __future__ import annotations

# Headers that belong to one function, not to a source file: an exact match's (app/exact_match_inputs.py) and the
# declarations source preparation wrote for it (app/source_preparation.py). A save binds these by function name: one
# that kept only the first kind lost the second, and three of an N64 game's matches stopped compiling against the
# shared header.
PRIVATE_HEADERS = ("exact_match_", "local_source_")
# These belong to functions too, though a save doesn't bind them: a donor's header kept by its content
# (app/exact_match_inputs.py) and a room host's (app/room_matches.py).
PRIVATE_UNITS = (*PRIVATE_HEADERS, "exact_header_", "room_verified_")


def private(unit: str | None) -> bool:
    return (unit or "").startswith(PRIVATE_UNITS)


def unit_at(store, project_id: int, segments, vram: int, rom_offset: int | None) -> str:
    """The unit of code at `vram`: that of the nearest function before it in its segment that is in a shared one, else
    the segment's name ('' when nothing maps the address, which compiles against the project's header)."""
    if rom_offset is None:
        return ""
    owners = [s for s in segments if s.rom_start <= rom_offset < s.rom_end
              and s.vram + rom_offset - s.rom_start == vram]
    if not owners:
        return ""
    owner = min(owners, key=lambda s: s.rom_end - s.rom_start)
    for row in store.all("SELECT unit FROM functions WHERE project_id=? AND rom_offset>=? AND rom_offset<? "
                         "AND vram-rom_offset=? ORDER BY rom_offset DESC",
                         project_id, owner.rom_start, rom_offset, vram - rom_offset):
        if row["unit"] and not private(row["unit"]):
            return row["unit"]
    return owner.name


def common_unit(rows) -> str | None:
    """The one unit consecutive pieces of a segment can share, or None when they are in different source files. A
    private unit is not a source file and never stands in the way; '' when the pieces only have different private ones."""
    units = {row["unit"] or "" for row in rows}
    if len(units) == 1:
        return units.pop()
    shared = {unit for unit in units if not private(unit)}
    return None if len(shared) > 1 else next(iter(shared), "")
