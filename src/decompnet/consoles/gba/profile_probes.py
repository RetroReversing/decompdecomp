"""The GBA's per-function compiler profiles, judged automatically under an open function's saved C (app/profile_probe.py:
the autopilot's saved-source pass and the Deep Permuter).

- GCC 2.96 (camelot-gcc), for agbcc code whose every instruction is right and only registers or their order differ: a
  compiler with another register order (it takes `r3` for scratch values first) and, unlike agbcc, a second scheduler
  for Thumb. A game set to agbcc had m2c's drafts at 15 (registers only) and 70 (two register and two reordered rows),
  each exact unchanged under 2.96. The toolchain's default flags carry Camelot's own `-fcall-used-r4`, so the flags
  are given in full. Its `-freorder-blocks` build too, which `-O2` leaves off: two drafts went 270 -> 0 only with it.
  A function already built with 2.96 is judged with that switch added.
- The other of agbcc and old_agbcc, for a near miss: a game mixes them, and C fitted to one can be exact under the other.
"""
from __future__ import annotations

GCC_296 = 'camelot-gcc'
GCC_296_FLAGS = ['-O2', '-mthumb', '-mthumb-interwork', '-mcpu=arm7tdmi']
REORDER = '-freorder-blocks'
GCC_296_REORDER = ['-O2', '-mthumb', '-mthumb-interwork', REORDER]
OTHER = {'agbcc': 'old_agbcc', 'old_agbcc': 'agbcc'}
NEAR = 100  # a score this low is a few register rows: worth the sibling build
# repair children of each text judged under GCC 2.96 too: a draft that lacked a call's argument was 75 under agbcc with or
# without it, 265 under 2.96 without and exact with, so neither the rule nor the compiler helped alone
CHILDREN = 16


def only_registers_and_order(rows) -> bool:
    """Every instruction is there: the rows that differ are registers and order, and there is at least one."""
    markers = {row[0] for row in rows} - {' '}
    return bool(markers) and markers <= {'r', 'o'}


def probes(facts) -> list[dict]:
    """The profiles worth one compile each for this function, the likeliest first."""
    own = facts.own
    toolchain = own.get('toolchain')
    if own.get('cmd'):
        return []
    flags = own.get('flags') or []
    flags = flags.split() if isinstance(flags, str) else list(flags)
    if toolchain == GCC_296:
        if REORDER in flags:
            return []
        return [{'toolchain': GCC_296, 'flags': [*flags, REORDER], 'family': 'gcc_296_reorder',
                 'why': 'GCC 2.96 lays basic blocks out another way with it, and -O2 leaves it off'}]
    if toolchain not in OTHER:
        return []
    out = []
    if only_registers_and_order(facts.rows):
        why = 'every instruction is right and only registers or their order differ, as between agbcc and GCC 2.96'
        out.append({'toolchain': GCC_296, 'flags': list(GCC_296_FLAGS), 'family': 'gcc_296', 'lead': True,
                    'children': CHILDREN, 'why': why})
        out.append({'toolchain': GCC_296, 'flags': list(GCC_296_REORDER), 'family': 'gcc_296_reorder', 'lead': True,
                    'why': why + ', with its blocks reordered'})
    if facts.score is not None and 0 < facts.score <= NEAR:
        # (old_agbcc refuses agbcc's own -fprologue-bugfix)
        out.append({'toolchain': OTHER[toolchain], 'flags': [f for f in flags if f != '-fprologue-bugfix'],
                    'family': 'sibling_agbcc', 'why': 'a near miss under one build of agbcc can be exact under the other'})
    return out
