"""A game's real title. A cartridge's header holds 20 characters, so projects are called "AERO FIGHTERS ASSAUL"."""

from __future__ import annotations

from functools import cache
from pathlib import Path


@cache
def _titles() -> dict[str, str]:
    lines = Path(__file__).with_name("titles.tsv").read_text(encoding="utf-8").splitlines()
    return dict(line.split("\t", 1) for line in lines if line and not line.startswith("#"))


def title(info: dict, name: str) -> str:
    """The title of the ROM `info` describes, `name` for one not in the list."""
    try:
        return _titles().get(f"{info['crc1']:08X} {info['crc2']:08X}", name)
    except (KeyError, TypeError, ValueError):
        return name
