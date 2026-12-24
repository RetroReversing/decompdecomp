"""What Check pictures, state and sound share: which console offers them, and how a finding names its function.

What is run and compared is the console's part (`Console.accuracy`: consoles/n64/accuracy.py, consoles/gba/accuracy.py);
picture_check.py, state_check.py and sound_check.py keep the jobs, results and summaries."""
from __future__ import annotations

from ..network import NetworkError


def part(net, proj, console, check: str, name: str, log=print):
    """The console's part for `check` ("pictures", "state" or "sound"), ready to run here; NetworkError says why not."""
    if check not in console.emulator_checks or not net.is_rom(proj):
        raise NetworkError(f"{console.name} has no {name} check in decompdecomp yet (ROADMAP.md): {name}s are checked on "
                           "N64 and GBA games")
    console.emulator.ensure(log)
    if reason := console.accuracy.missing(console):
        raise NetworkError(reason)
    return console.accuracy


def located_sentence(located: dict | None) -> str | None:
    """A finding's function in words: what switching it back to the ROM's own code did."""
    if not located:
        return None
    return (f"Switching {located['function']} to the ROM's own code removes the first difference"
            + ("." if located.get("alone") else ", together with the functions before it in the list: "
               "more than one function may be wrong."))
