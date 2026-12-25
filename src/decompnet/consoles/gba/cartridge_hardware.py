"""Cartridges with hardware of their own that mGBA doesn't have, and the words to hold in its place (held_values.py).

Action Replay MAX: the switch on its case is read from the cartridge's status register, 0x09FE01C0: on when bits 13
and 14 are set. (With revision 1 in 0x09FE0160 it is bit 9, clear when on; that register reads 0 here.) At start it
waits for "on". Its flash, link port and the pass-through slot for a game aren't there, so starting a game isn't
reached. It is told by the two registers' addresses in its code and its own notice, not by a hash, so another
version, or an image a check shifted, is recognised too.
"""
from __future__ import annotations

import mmap
import struct
from pathlib import Path

SWITCH, REVISION = 0x09FE01C0, 0x09FE0160
SWITCH_ON = 0x6000
NOTICE = b"The Action Replay switch is"


def automatic_values(rom: Path) -> list[dict]:
    with open(rom, "rb") as f:
        try:
            image = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        except ValueError:  # an empty file
            return []
        with image:
            if any(image.find(mark) < 0 for mark in (NOTICE, struct.pack("<I", SWITCH), struct.pack("<I", REVISION))):
                return []
    return [{"address": f"{SWITCH:X}", "value": f"{SWITCH_ON:X}", "note": "Action Replay switch: ON"}]
