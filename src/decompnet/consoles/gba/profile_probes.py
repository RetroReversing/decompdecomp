"""The GBA's per-function compiler profiles, judged automatically under an open function's saved C (app/profile_probe.py:
the autopilot's saved-source pass and the Deep Permuter).

- GCC 2.96 (camelot-gcc), for agbcc code whose every instruction is right and only registers or their order differ: a
  compiler with another register order (it takes `r3` for scratch values first) and, unlike agbcc, a second scheduler
  for Thumb. A game set to agbcc had m2c's drafts at 15 (registers only) and 70 (two register and two reordered rows),
  each exact unchanged under 2.96. The toolchain's default flags carry Camelot's own `-fcall-used-r4`, so the flags
  are given in full. Its `-freorder-blocks` build too, which `-O2` leaves off: two drafts went 270 -> 0 only with it.
  A Thumb function that saves r8 and never r7 is judged with those registers reserved (-ffixed-rN).
  A function already built with 2.96 is judged with that switch added. A target with code after its epilogue that
  branches back (into the epilogue, or a loop's step to its test) is what only that switch writes, so it is judged at -O2 and -O1 whatever its diff says (-O2
  moves a short arm above the compare, -O1 keeps both), and at -O1 with -O2's passes named one by one: GCC 2.96's
  BRANCH_COST is 1 at -O2 and 0 at -O1, so ifcvt.c moves no arm while the rest is still -O2's code (2315 -> 0). A function already built with 2.96 is
  judged that way whatever follows its epilogue, and always without strict aliasing as well. One whose prologue
  sets a high register to a constant after lowering sp is judged with -mno-sched-prolog (60 -> 0 with a repair), and
  one with a loop that stores through a base and a stepped offset with -fno-strength-reduce (7860 -> 0 with repairs).
- GCC 2.96 for ARM code set to agbcc_arm, in a game that builds with 2.96 elsewhere (its project's compiler, or that of
  functions already moved to it) or when only registers and order differ: 2.96 makes both kinds of code, by `-mthumb`.
  A game's run of ARM functions stayed at 1145 and 1545 under agbcc_arm, and was 80 and 25 with no C change under 2.96.
- GCC 3.0 (gcc-3.0-gba), which some later games were built with: after GCC 2.96 for the same rows, for every function
  set to 2.96 (a game without its compiler here is decompiled with 2.96, the closest), and for ARM functions of a game
  that builds with 3.0. A function already built with 3.0 is judged without its global CSE pass too: in one game most
  functions were exact at -O2 and a few only with -fno-gcse. An agbcc function's repair children are judged under it as
  under 2.96: a wrapper's draft was 220 under agbcc, 20 under 2.96, 80 under 3.0, and exact only under 3.0 once its
  callee was declared void. An ARM one whose target ends in `b <function>` is judged
  without -mthumb-interwork as well: with it GCC jumps to a public callee only when the same file already wrote that
  callee out (arm.c, arm_function_ok_for_sibcall), so C judged alone calls it and returns (1020 -> 0, no `bx` in either).
- GCC 2.96 without -mthumb-interwork, for a target that loads or stores through two registers whose first was itself
  read from memory (`ldr r5, [r4, #4]; ..; ldrb r0, [r5, r3]`) where agbcc adds them first: agbcc's reload_combine
  only merges that `adds` when the base is a constant it can move. At -O1 too (465 -> 30, -O2 300).
- The other of agbcc and old_agbcc, at the function's own level and at -O1 (-O2 for a -O1 function), whatever its
  score: a game mixes them, and C fitted to one can be exact or far closer under the other. In a game set to agbcc -O2,
  saved bests judged under old_agbcc -O1 went from 965 to 250 and from 560 to 105, and 14 functions matched; agbcc -O1
  (the level probes' own trial) left most where they were. For a near miss they are `quick`: judged as soon as a draft
  lands near, in autopilot's draft stage.
"""
from __future__ import annotations

import re

GCC_296 = 'camelot-gcc'
GCC_296_FLAGS = ['-O2', '-mthumb', '-mthumb-interwork', '-mcpu=arm7tdmi']
GCC_296_ARM_FLAGS = [f for f in GCC_296_FLAGS if f != '-mthumb']
REORDER = '-freorder-blocks'
GCC_30 = 'gcc-3.0-gba'
GCC_30_FLAGS = list(GCC_296_FLAGS)
GCC_30_ARM_FLAGS = list(GCC_296_ARM_FLAGS)
NO_GCSE = '-fno-gcse'
GCC_296_REORDER = ['-O2', '-mthumb', '-mthumb-interwork', REORDER]
# what toplev.c turns on at -O2, for code that is -O2's but for the arm ifcvt.c moved above its compare
O2_PASSES = ('-foptimize-sibling-calls -fcse-follow-jumps -fcse-skip-blocks -fgcse -fexpensive-optimizations '
             '-fstrength-reduce -frerun-cse-after-loop -frerun-loop-opt -fcaller-saves -fforce-mem -fschedule-insns '
             '-fschedule-insns2 -fregmove -fstrict-aliasing').split()
OTHER = {'agbcc': 'old_agbcc', 'old_agbcc': 'agbcc'}
PROLOGUE = 16  # bytes a Thumb GCC prologue's pushes and high-register copies take
NEAR = 100  # a score this low is a few register rows: worth the sibling build
# repair children of each text judged under GCC 2.96 too: a draft that lacked a call's argument was 75 under agbcc with or
# without it, 265 under 2.96 without and exact with, so neither the rule nor the compiler helped alone
CHILDREN = 16


def code_after_epilogue(code: bytes) -> bool:
    """Whether a return is followed by more of the function that ends in a `b` back: into that epilogue, or before it to
    the test of a loop whose step was laid out last (`pop {r1}; bx r1; adds r4, #1; b LOOP`, 430 -> 0 by profile)."""
    returns = []
    for at in range(0, len(code) - 1, 2):
        word = int.from_bytes(code[at:at + 2], 'little')
        if word & 0xFF87 == 0x4700 or word & 0xFF00 == 0xBD00:  # bx rN, pop {..., pc}
            returns.append(at)
        elif word & 0xF800 == 0xE000:
            target = at + 4 + ((word & 0x7FF) - ((word & 0x400) << 1)) * 2
            if 0 <= target and any(target <= end < at for end in returns):
                return True
    return False


def reordered(flags, level: str) -> list[str]:
    """`flags` at `level`, with blocks reordered."""
    out = [level if f.startswith('-O') else f for f in flags]
    return out if REORDER in out else [*out, REORDER]


def zero_after_stack(code: bytes) -> bool:
    """Whether a Thumb prologue lowers sp and only then sets a high register to a constant (`sub sp, #K; movs r3, #0;
    mov rHigh, r3`). GCC 2.96's scheduler puts that `movs` first unless -mno-sched-prolog blocks it at the `sub`."""
    words = [int.from_bytes(code[at:at + 2], 'little') for at in range(0, min(len(code) - 1, 2 * PROLOGUE), 2)]
    return any(sub & 0xFF80 == 0xB080 and load & 0xF800 == 0x2000 and move & 0xFF80 == 0x4680
               and (move >> 3) & 0xF == (load >> 8) & 7 for sub, load, move in zip(words, words[1:], words[2:]))


def indexed_store_in_loop(code: bytes) -> bool:
    """Whether a Thumb loop stores through a register pair, adds that same pair and steps one of the two (`adds r3, r0,
    r1; strh r6, [r1, r0]; ..; adds r1, #8`): GCC 2.96's strength reduction would make the address one stepped pointer."""
    words = [int.from_bytes(code[at:at + 2], 'little') for at in range(0, len(code) - 1, 2)]
    for end, word in enumerate(words):
        if word & 0xF000 != 0xD000 or word & 0x0F00 >= 0x0E00 or not word & 0x80:  # a conditional branch backwards
            continue
        body = words[max(0, end + 2 + (word & 0xFF) - 0x100):end]
        pairs = [{(w >> 3) & 7, (w >> 6) & 7} for w in body if w & 0xFE00 in (0x5000, 0x5200, 0x5400)]
        sums = [{(w >> 3) & 7, (w >> 6) & 7} for w in body if w & 0xFE00 == 0x1800]
        stepped = {(w >> 8) & 7 for w in body if w & 0xF800 == 0x3000}
        if any(pair in sums and pair & stepped for pair in pairs):
            return True
    return False


def unsaved_registers(code: bytes) -> list[str]:
    """The flags reserving whichever of r7, r9 and r10 a Thumb function never saves while it does save r8: agbcc's
    allocator takes r7 before r8, so a target that skipped r7 was built with it reserved."""
    words = [int.from_bytes(code[at:at + 2], 'little') for at in range(0, min(len(code) - 1, PROLOGUE), 2)]
    if not words or words[0] & 0xFF00 != 0xB500 or words[0] & 0x80:  # not `push {..., lr}`, or r7 is saved
        return []
    moved = set()
    for word in words[1:]:
        if word & 0xFF80 == 0x4600 or word & 0xFFC0 == 0x4640:  # mov rLow, rHigh
            moved.add((word >> 3) & 0xF)
        elif word & 0xFE00 != 0xB400:  # the pushes of those copies; anything else ends the prologue
            break
    if 8 not in moved:
        return []
    return [f'-ffixed-r{n}' for n in (7, 9, 10) if n not in moved]


def leaves_by_a_branch(code: bytes) -> bool:
    """Whether an ARM function hands over to another with an unconditional `b` out of itself, and nowhere returns with
    `bx lr` (code built without -mthumb-interwork has none)."""
    words = [int.from_bytes(code[at:at + 4], 'little') for at in range(0, len(code) - 3, 4)]
    if 0xE12FFF1E in words:
        return False
    # the callee is a function away: a literal pool's word that reads as `b` seldom lands inside the cartridge or RAM
    return any(word >> 24 == 0xEA and not 0 <= at * 4 + 8 + (((word & 0xFFFFFF) ^ 0x800000) - 0x800000) * 4 < len(code)
               for at, word in enumerate(words))


INDEXED = re.compile(r'(ldr[bh]?|str[bh]?) (r\d+), \[(r\d+), (r\d+)\]')
LOADED = re.compile(r'ldr\w* (r\d+), \[r\d+[,\]]')
READS_FIRST = ('str', 'cmp', 'cmn', 'tst')
LOW = {f'r{n}' for n in range(8)}


def indexed_through_a_loaded_base(rows) -> bool:
    """Whether the target reads or writes `[base, index]` where our code has one register, with a base that was itself
    read from memory. Not the signed loads, which Thumb only has in that form. Code that reads a register it never set
    is somebody's assembly, whose addressing says nothing about a compiler."""
    known, loaded, found = {'r0', 'r1', 'r2', 'r3'}, set(), False
    for marker, target, ours in rows:
        op, _, operands = target.partition(' ')
        if not op or op in ('push', 'pop') or op.startswith('b'):  # (a call leaves its result in r0, set all along)
            continue
        named = re.findall(r'\br\d+\b', operands)
        writes = named[0] if named and not op.startswith(READS_FIRST) else None
        reads = named if writes is None else named[1:] + (named[:1] if operands.count(',') == 1 and '[' not in operands
                                                          and not op.startswith('mov') else [])
        if (LOW & set(reads)) - known:
            return False
        if marker != ' ' and (access := INDEXED.fullmatch(target)) and access[3] in loaded:
            found = found or re.fullmatch(rf'{access[1]} r\d+, \[r\d+\]', ours) is not None
        if writes:
            known.add(writes)
            (loaded.add if LOADED.match(target) else loaded.discard)(writes)
    return found


def only_registers_and_order(rows) -> bool:
    """Every instruction is there: the rows that differ are registers and order, and there is at least one. Order is not
    always marked as such: three constants loaded for a call in another order pair up as changed, missing and extra
    rows, so both sides' instructions are counted too, registers aside."""
    markers = {row[0] for row in rows} - {' '}
    if not markers or markers <= {'r', 'o'}:
        return bool(markers)
    target, ours = (sorted(re.sub(r'\br\d+\b', 'r', row[side]) for row in rows if row[side]) for side in (1, 2))
    return target == ours


def builds_with(facts, wanted: str) -> bool:
    """Whether the game is known to use this compiler: its own compiler, or functions moved to it."""
    return ((facts.default or {}).get('toolchain') == wanted
            or any(toolchain == wanted for toolchain, _flags in [*facts.common, *facts.votes]))


def sibling_call(flags) -> dict:
    return {'toolchain': GCC_30, 'flags': [f for f in flags if f != '-mthumb-interwork'], 'family': 'gcc_30_sibling_call',
            'lead': True, 'why': 'the target ends by jumping to another function, which GCC 3.0 with -mthumb-interwork only '
                                 'does when the same file already holds that function'}


def arm_probes(facts) -> list[dict]:
    """An ARM function set to agbcc_arm, under GCC 2.96 and GCC 3.0 without -mthumb."""
    newer = []
    if builds_with(facts, GCC_30):
        newer = [{'toolchain': GCC_30, 'flags': list(GCC_30_ARM_FLAGS), 'family': 'gcc_30_arm', 'lead': True,
                  'why': 'the game builds with GCC 3.0 elsewhere, which makes ARM code too'}]
    elif only_registers_and_order(facts.rows):
        newer = [{'toolchain': GCC_30, 'flags': list(GCC_30_ARM_FLAGS), 'family': 'gcc_30_arm',
                  'why': 'every instruction is right and only registers or their order differ: GCC 3.0 allocates '
                         'them another way'}]
    if newer and leaves_by_a_branch(facts.code):
        newer.append(sibling_call(GCC_30_ARM_FLAGS))
    if builds_with(facts, GCC_296):
        why = 'the game builds with GCC 2.96 elsewhere, which makes ARM code too'
    elif only_registers_and_order(facts.rows):
        why = 'every instruction is right and only registers or their order differ, as between agbcc_arm and GCC 2.96'
    else:
        return newer
    return [{'toolchain': GCC_296, 'flags': [*GCC_296_ARM_FLAGS, REORDER], 'family': 'gcc_296_arm', 'lead': True,
             'children': CHILDREN, 'why': why + ', with its blocks reordered'},
            {'toolchain': GCC_296, 'flags': list(GCC_296_ARM_FLAGS), 'family': 'gcc_296_arm', 'lead': True, 'why': why},
            *newer]


def o2_passes(base, family: str, why: str) -> list[dict]:
    """`base` at -O1 with -O2's passes named, keeping strict aliasing and not: two functions were exact only without
    it (strict 60). Nothing for flags that already choose among those passes."""
    o1 = reordered(base, '-O1')
    if any(f.replace('-fno-', '-f') in O2_PASSES for f in o1):
        return []
    return [{'toolchain': GCC_296, 'flags': [*o1, *passes], 'family': family, 'lead': True, 'why': why}
            for passes in (O2_PASSES, [f.replace('-fstrict', '-fno-strict') for f in O2_PASSES])]


def probes(facts) -> list[dict]:
    """The profiles worth one compile each for this function, the likeliest first."""
    own = facts.own
    toolchain = own.get('toolchain')
    if own.get('cmd'):
        return []
    flags = own.get('flags') or []
    flags = flags.split() if isinstance(flags, str) else list(flags)
    if toolchain == 'agbcc_arm':
        return arm_probes(facts)
    if toolchain == GCC_30:
        out = []
        if '-mthumb' not in flags and '-mthumb-interwork' in flags and leaves_by_a_branch(facts.code):
            out.append(sibling_call(flags))
        if NO_GCSE in flags:
            return out
        return [*out, {'toolchain': GCC_30, 'flags': [*flags, NO_GCSE], 'family': 'gcc_30_gcse', 'lead': True,
                 'why': 'some functions of a GCC 3.0 game are exact only without its global CSE pass'}]
    if toolchain != GCC_296 and toolchain not in OTHER:
        return []
    out = []
    if code_after_epilogue(facts.code):
        base = flags if toolchain == GCC_296 else GCC_296_REORDER
        out += [{'toolchain': GCC_296, 'flags': reordered(base, level), 'family': 'gcc_296_epilogue', 'lead': True,
                 'why': 'code follows the epilogue and branches back into it, which only reordered blocks write'}
                for level in ('-O2', '-O1')]
        out += o2_passes(base, 'gcc_296_epilogue', "code follows the epilogue: -O2's passes without its move of a "
                                                   'short arm above the compare')
    if toolchain == GCC_296:
        if not code_after_epilogue(facts.code):  # (a `return` in the middle that later tests branch back to, too)
            out += o2_passes(reordered(flags, '-O2'), 'gcc_296_passes',
                             "-O2's passes without its move of a short arm above the compare, with and without strict aliasing")
        if REORDER not in flags:
            out.append({'toolchain': GCC_296, 'flags': [*flags, REORDER], 'family': 'gcc_296_reorder',
                        'why': 'GCC 2.96 lays basic blocks out another way with it, and -O2 leaves it off'})
        why = 'a later game may be built with GCC 3.0, which GCC 2.96 only stands in for'
        out += [{'toolchain': GCC_30, 'flags': list(GCC_30_FLAGS), 'family': 'gcc_30', 'lead': True,
                 'children': CHILDREN, 'why': why},
                {'toolchain': GCC_30, 'flags': [*GCC_30_FLAGS, NO_GCSE], 'family': 'gcc_30_gcse', 'why': why}]
        if zero_after_stack(facts.code) and '-mno-sched-prolog' not in flags:
            out.append({'toolchain': GCC_296, 'flags': [*(flags or GCC_296_REORDER), '-mno-sched-prolog'],
                        'family': 'gcc_296_prolog', 'lead': True, 'children': CHILDREN,
                        'why': 'the target lowers sp before it sets a high register to a constant, which the scheduler '
                               'turns round unless the prologue is left unscheduled'})
        if indexed_store_in_loop(facts.code) and '-fno-strength-reduce' not in flags:
            out.append({'toolchain': GCC_296, 'flags': [*(flags or GCC_296_REORDER), '-fno-strength-reduce'],
                        'family': 'gcc_296_indexed', 'lead': True, 'children': CHILDREN,
                        'why': 'a loop of the target stores through a base and a stepped offset, which strength '
                               'reduction would make one stepped pointer'})
        return out
    if fixed := [f for f in unsaved_registers(facts.code) if f not in flags]:
        for reserved in [fixed[:1], fixed] if len(fixed) > 1 else [fixed]:
            out.append({'toolchain': toolchain, 'flags': [*flags, *reserved], 'family': 'reserved_registers', 'lead': True,
                        'children': CHILDREN, 'why': 'the target saves r8 and never r7, which the allocator takes first'})
    if indexed_through_a_loaded_base(facts.rows):
        returns_by_bx = any(int.from_bytes(facts.code[at:at + 2], 'little') & 0xFF87 == 0x4700
                            for at in range(0, len(facts.code) - 1, 2))
        out += [{'toolchain': GCC_296, 'flags': [level, '-mthumb', *(['-mthumb-interwork'] if returns_by_bx else [])],
                 'family': 'gcc_296_base', 'lead': True, 'children': CHILDREN,
                 'why': 'the target indexes a pointer it just loaded in one access, where agbcc adds the two first'}
                for level in ('-O1', '-O2')]
    if only_registers_and_order(facts.rows):
        why = 'every instruction is right and only registers or their order differ, as between agbcc and GCC 2.96'
        out.append({'toolchain': GCC_296, 'flags': list(GCC_296_FLAGS), 'family': 'gcc_296', 'lead': True,
                    'children': CHILDREN, 'why': why})
        out.append({'toolchain': GCC_296, 'flags': list(GCC_296_REORDER), 'family': 'gcc_296_reorder', 'lead': True,
                    'why': why + ', with its blocks reordered'})
    if only_registers_and_order(facts.rows) or builds_with(facts, GCC_30):
        out.append({'toolchain': GCC_30, 'flags': list(GCC_30_FLAGS), 'family': 'gcc_30', 'lead': True,
                    'children': CHILDREN, 'why': 'the game builds with GCC 3.0 elsewhere' if builds_with(facts, GCC_30) else
                    'every instruction is right and only registers or their order differ: GCC 3.0 '
                    'allocates them another way'})
    return out + sibling_probes(toolchain, flags, facts.score)


def sibling_probes(toolchain, flags, score) -> list[dict]:
    """The other build of agbcc, at these flags and at the other of -O1 and -O2."""
    # (old_agbcc refuses agbcc's own -fprologue-bugfix)
    kept = [f for f in flags if f != '-fprologue-bugfix']
    level = '-O2' if '-O1' in kept else '-O1'
    other = [level if f.startswith('-O') else f for f in kept]
    if level not in other:
        other.append(level)
    near = score is not None and 0 < score <= NEAR
    return [{'toolchain': OTHER[toolchain], 'flags': built, 'family': 'sibling_agbcc', 'quick': near,
             'why': 'a game mixes the two builds of agbcc: C that is far off under one can be exact or close under the other'}
            for built in (kept, other)]
