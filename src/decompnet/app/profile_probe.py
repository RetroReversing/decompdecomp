"""The profile probe: an open function's saved C judged under the few per-function compiler profiles its target points to.

An N64 game's default profile (SN GCC 2.8.1, `-mfp64`) was wrong for about two-thirds of the ~1,000 functions an agent
matched by hand, and the right one was one of a small family each with a tell in the target's own code: another
floating-point register file (`-mfp32`), another small-data threshold (`-G8`, the float pool read through `$at`), an
older compiler (an epilogue `jr ra; nop` that SN GCC 2.8.1 never leaves; SN 2.7.2's builds), or a library's own compiler
(KMC GCC 2.7.2 for libultra). Agents found each by calling `compiler_experiments` function by function, slowly. This step
does it where the permuter and the autopilot already are, with no model:

1. decide (`plan`): from the saved C's diff, the target's bytes, the function's library identity and the profiles its
   matched neighbours were built with, which profiles are plausible. No evidence, no compile: a function with nothing
   pointing anywhere is not tried. `Console.profile_probes` adds the console's own (consoles/n64/profile_probes.py:
   SN 2.7.2 builds and KMC for libultra); the MIPS GCC ones that depend only on flags (`-mfp32`, `-G`, and both) and the
   neighbours' vote are here, and so is `-fforce-addr` for a target that reads offsets off a held symbol address.
   A register copy only the target has points to GCC without its second CSE pass (`second_cse`).
   The -O levels need no evidence (opt_levels.py): every function's own flags at each other
   level of its compiler, on any processor.
   A function that left the project's compiler is judged under it again (`project_default`), and under an IDO project's
   flags with `-g3` too (`project_default_twins`).
   An IDO function whose code shows the other instruction set than its flags name (`-mips1` puts a `nop` after a load
   that is used next, `-mips2` never does) gets its levels with that one instead (`level_probes`). When its code shows
   neither, the other one is judged too, at its own level (opt_levels.ido_unshown_isa).
2. judge (`run`): each profile through deep_profiles.probe, the same call the permuter's profile sweep uses, so a result
   is cached durably per (function, saved C, build inputs, profile) and never compiled twice, and an EXACT pair is
   rechecked and applied for that function only through `suggest`, with the project's own rule for automatic compiler
   changes (a project that doesn't apply them leaves the exact pair on the project page). The machine draft, when it is
   not the saved C, is judged under each profile too: under another profile it is often the closer text. Floating-point,
   small-data and scheduling variants apply like any other profile here: the permuter's sweep leaves them to review, but
   they are what this step is for, and only an exact, rechecked pair is ever applied. So is the saved C with its
   fences opened and its scaffolding stripped (`plain_form`), under the profiles of another compiler.
3. say (`diagnose`): the best profile that was not exact is a note on the function ("-mfp32: 20 against 380") for the
   agent that picks it up next. It changes nothing: never a compiler range, never a non-exact profile.
4. search (`closer_level`, profile_climb.explore_level): when a level is clearly closer, the Deep Permuter repairs the C
   under that level. The draft is compared with itself (its score under the level against its score under the
   function's own settings): the saved C was climbed under the own settings, and one that scored 145 there and 450
   under -O1 hid a draft at 250 under -O1 that three repairs made exact.
   When another compiler came closest, its own other -O levels are judged as well (`other_compiler_levels`). When the
   target shows that the function's compiler did not build it (a console hint marked `refuted`), the search goes on
   under the compilers the hint names, closer or not (`refuted_lead`).

Cost, once per function, saved C and build inputs, for a GCC function at -O2 (-O0, -O1, -O3, -Os): up to 4 compiles
for the saved C, 4 for the draft and 1 for the draft under its own settings (IDO: 6 and 6, with its -g3 twins); a
saved C with scaffolding adds one per profile of another compiler, and a closer compiler's levels at most OTHER_LEVELS.
A verdict the sweep or an earlier pass
kept is not compiled again. The search under a closer level comes out of the pass's own allowance (at most a quarter of
what is left, profile_climb).

A static helper of a library SGI built at -O3 is judged in one unit with its callers first (library_units.py): no profile
of the function alone reaches it.

A pass's record also names the profile its matched neighbours had settled on (`neighbour_lead`), so a function probed
before its neighbours matched is probed again, once, when they all turn out to share a profile it lacks.

Both callers hold the function the way they always do and stop through their own Stop: the Deep Permuter after its
profile sweep (deep_permuter.py) and the autopilot's saved-source pass (profile_probe_autopilot.py, which leaves the
search of step 4 to the Deep Permuter). A Deep Permuter pass that doesn't repeat finished functions still gives them
this probe (profile_probe_autopilot.catch_up). A project nobody is
working on is not touched (project_activity). ROM mode only: a project-mode build gives each source file its compiler
(`Console.file_compiler`) and `try_compiler` switches it; that is ROADMAP.md's "Profile probes for project mode".
The decision rules read code and flags only; they never compile.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Callable

from ..arch.mips_profile_evidence import (
    float_pool_through_at,
    has_call,
    keeps_frame_pointer,
    reads_through_held_address,
    reloads_call_argument_address,
    saves_before_parameter_moves,
    stages_load_address,
    words_of,
)

ADJACENT_GAP = 8  # bytes of padding that still leaves two functions side by side
MAX_PROBES = 10  # profiles the evidence names, judged per function and saved C (the -O levels come on top)
NEIGHBOUR_MIN = 3  # matched neighbours on one other profile that make it the first profile to judge
NEIGHBOUR_SHARE = 2 / 3
NOTE_AT = 0.9  # a non-exact profile is told to the next agent when it scores at most this share of the saved C's own score
COMMON_MIN = 5  # functions of the project on one per-function profile before it is worth judging under an unrelated one
CHILD_PROBES = 64  # compiles the autopilot's pass allows for repair children (judge_children)
NEAR_EXACT = 30  # a profile that scores the text this low, and clearly closer, is worth its repair children there
NEAR_CHILDREN = 32  # ... at most this many of them, within CHILD_PROBES
CXX_CHILDREN = 8  # repair children of each text judged under a C++ profile (target_signs)
IDO_ISA_CHILDREN = 8  # children per text for one close sibling ISA, within CHILD_PROBES
COMMON_PROBES = 2  # ... at most this many of them, the most used first
RESERVE = 3  # compiles left in a search's allowance before one more profile: its own, and the two an exact apply rechecks with
# v2: a v1 pass that ran in the Deep Permuter's batch right after the profile sweep kept no scores for the pairs the sweep
# had just judged (deep_profiles.probe read only their queued outcome), and was still marked finished with no note: a
# new signature redoes those passes once, from the judge's cache, so they need no compile
# v3: the project's most used per-function profiles are planned too, so passes finished without them run again (cached
# verdicts need no compile)
# v4: every -O level of the function's compiler is judged, so passes finished without them run again
# v5: the draft's record arrays are judged under -O1 too (judge_record_arrays)
# v6: -fforce-addr for targets that read offsets off a held symbol address
# v7: the draft's address-named tables are judged as record arrays under -O1 too
# v8: the draft's float-bit arguments and switch width are judged under -O1 too (draft_constants)
# v9: ... and its unsigned-to-double conversions
# v10: kept other-profile attempts, missing draft externs, and clean_rewrite under -O0/-O1
# v11: a clearly closer project profile is searched under too (climb_keys), so passes that only noted one
# run again (cached verdicts need no compile) and hand it to the search
# v12: a closer neighbours' profile that was not adopted (no automatic compiler changes, or the function was held) is
# searched under too (neighbour_lead_unadopted)
# v13: a KMC function whose target copies registers with daddu is probed under gcc-2.8.1-pm (profile_probes.py)
# v14: the saved C's plain form is judged under other compilers' profiles too (plain_form)
# v15: a KMC function that releases its frame before `jr ra; nop` is probed under SN 2.7.2's builds (profile_probes.py)
# v16: IDO's -g3 is judged like a level (opt_levels.py), and an IDO function built -g gets its -O levels without the -g
# v17: a library function of an IDO game is probed under libultra's own flags (profile_probes.py)
# v18: a function moved to a GCC is searched under its IDO project's -g3 when that is clearly closer (climb_keys)
# v19: an agbcc_arm function of a game that uses GCC 2.96 is judged under it (consoles/gba/profile_probes.py)
# v20: more signs of NCC's C++, whose repair children are judged under it (ido_releases)
# v21: GCC 2.96 for a loaded base indexed in one access, GCC 3.0 without interwork for a sibling call (consoles/gba)
# v22: an agbcc draft whose diff is only order, however its rows pair up, and its repair children under GCC 3.0
# v23: -mno-split-addresses for SN 2.8.1 where only the diff's rows show a global loaded through `$at`
SIGNATURE = 'profile-probe-v23:'
FP_FLAGS = ('-mfp32', '-mfp64')
# libultra's own names: osXxx, __osXxx, __rmon*, __sc*, the routines whose compiler was the library's, not the game's
LIBRARY_NAME = re.compile(r'^_{0,2}(?:os[A-Z]|rmon|sc[A-Z])')

@dataclass
class Facts:
    """What the rules read about one function: no database, no compiler."""
    own: dict  # the profile its saved C is judged under: {'toolchain', 'flags'}
    words: list[int] = field(default_factory=list)  # the target's instructions
    rows: list = field(default_factory=list)  # the diff of the saved C under `own`: [(marker, target, ours)]
    arch: str = 'mips'
    big_endian: bool = True
    name: str = ''
    vram: int = 0
    sdk: bool = False  # library detection names it a library function
    votes: Counter = field(default_factory=Counter)  # matched neighbours per (toolchain, flags)
    read: int = 0  # neighbours read
    common: Counter = field(default_factory=Counter)  # the project's functions per per-function (toolchain, flags)
    ready: Callable[[str], bool] = lambda toolchain: True  # whether a toolchain is installed and runs
    asm: str = ''
    source: str = ''
    header: str = ''
    default: dict | None = None  # the project's own compiler, whatever this function is built with
    score: int | None = None  # the saved C's score under `own`
    code: bytes = b''  # the target's bytes
    class_table: tuple | None = None  # the C++ profile of a matched function in its class table (class_table_profiles)
    adjacent: tuple = ()  # [(name, toolchain, flags)] of the matched functions right before and after it


def key(profile) -> tuple:
    flags = profile['flags']
    return profile['toolchain'], tuple(flags.split() if isinstance(flags, str) else flags)


def probe(profile, family, why) -> dict:
    flags = profile['flags']
    return {'toolchain': profile['toolchain'], 'flags': flags.split() if isinstance(flags, str) else list(flags),
            'family': family, 'why': why}


# --- the decision -----------------------------------------------------------------------------------------------------

def explicit_fp(flags) -> bool:
    return any(f in FP_FLAGS for f in flags)


def mips_gcc(facts) -> list[dict]:
    """Probes that depend only on the MIPS GCC flags the profile names: the other floating-point register file, another
    `-G`, and both together (the float pool words and the `FP` rows of one function name each its own half)."""
    from . import fp_fingerprints, small_data_fingerprints
    own = facts.own
    if facts.arch != 'mips' or own.get('cmd') or not own.get('toolchain') or own['toolchain'].startswith('ido-'):
        return []
    flags = list(own['flags'])
    out = []
    code = b''.join(w.to_bytes(4, 'big' if facts.big_endian else 'little') for w in facts.words)
    fp = None
    if explicit_fp(flags):
        fp = fp_fingerprints.probe(own, code, facts.rows, facts.big_endian)
        if fp:
            out.append(probe({'toolchain': own['toolchain'], 'flags': fp}, 'fp',
                             fp_fingerprints.why(flags, code, facts.rows, facts.big_endian) or 'its floating-point registers'))
    if small_data_fingerprints.threshold(flags) is not None:
        for variant in small_data_fingerprints.probes(own, facts.rows):
            out.append(probe({'toolchain': own['toolchain'], 'flags': variant}, 'small_data',
                             small_data_fingerprints.why(flags, facts.rows) or 'its address rows'))
        # the float pool read through `$at` and the other register file together: neither alone moves the rows
        # of the other, so the diff under either flag alone shows the other's rows (-G8 -mfp32 in the hand matches)
        if fp and float_pool_through_at(facts.words) and small_data_fingerprints.threshold(flags) != 8:
            both = small_data_fingerprints.with_threshold(fp, 8)
            out.append(probe({'toolchain': own['toolchain'], 'flags': both}, 'small_data_fp',
                             'the target reads its float pool through $at (small data) and uses the other FP register file'))
    out += force_addr(facts, flags)
    out += second_cse(own, facts.rows)
    off = '-fno-expensive-optimizations'
    if own['toolchain'] == 'gcc-2.7.2-kmc' and off not in flags and reloads_call_argument_address(facts.words):
        out.append(probe({'toolchain': own['toolchain'], 'flags': [*flags, off]}, 'reload_address',
                         "the target builds a call's address argument again after the call"))
    return out


def second_cse(own, rows) -> list[dict]:
    """`own` without GCC's second CSE pass, when the diff `rows` point to it (profile_hypotheses.second_cse_probe)."""
    from . import profile_hypotheses
    flags = profile_hypotheses.second_cse_probe(own, rows)
    return [probe({'toolchain': own['toolchain'], 'flags': flags}, 'second_cse',
                  "the target keeps a register copy that GCC's second CSE pass removes")] if flags else []


def second_cse_after_fp(net, proj, fn, planned, scores, own_score) -> list[dict]:
    """The same under the other floating-point register file, when the saved C is closer there: its rows under the
    function's own flags are full of FP registers and hide the copy. The collision routine above was 3119 as its project
    builds, 255 with `-mfp32` alone, and exact with both flags. One compile for the rows, one for the profile."""
    from . import profile_detection
    judged = {key(item) for item in planned}
    out = []
    for entry in scores:
        if entry.get('family') != 'fp' or entry['score'] is None or entry.get('draft') or entry.get('source') \
                or own_score is None or entry['score'] >= own_score:
            continue
        rows = profile_detection.profile_rows(net, proj, fn, entry)
        out += [item for item in second_cse(entry, rows) if key(item) not in judged]
    return out


def force_addr(facts, flags) -> list[dict]:
    """`-fforce-addr`, under the function's own level and under `-O1`, for a target that reads offsets off a held symbol
    address: a rectangle-filling routine read `2($a2)`, `4($a2)`, `6($a2)` where every spelling under `-O1` and `-O2`
    gave absolute `%lo(sym + 2)` reads, and its plain C was exact under `-O1 -fforce-addr`."""
    if '-fforce-addr' in flags or not reads_through_held_address(facts.words):
        return []
    variants = [[*flags, '-fforce-addr']]
    lowered = ['-O1' if re.fullmatch(r'-O[23s]?', f) else f for f in flags]
    if lowered != flags:
        variants.append([*lowered, '-fforce-addr'])
    return [probe({'toolchain': facts.own['toolchain'], 'flags': variant}, 'force_addr',
                  'the target reads offsets off a register holding a symbol\'s address') for variant in variants]


def float_profile_hint(arch, own, code, big_endian=True) -> str:
    """One line for an open function's brief when its target was built with the other floating-point register file than
    its profile names, or ''. An N64 game's functions sat under `-mfp64` for days while agents rewrote source for
    register rows only `-mfp32` gives, and many matched on that flag alone: the target says so before the first compile.
    It reads code and flags only and changes no setting."""
    from . import fp_fingerprints
    flags = list(own.get('flags') or ())
    if arch != 'mips' or own.get('cmd') or not code or not own.get('toolchain') or own['toolchain'].startswith('ido-') \
            or not explicit_fp(flags):
        return ''
    why = fp_fingerprints.why(flags, bytes(code), (), big_endian)
    if why is None:
        return ''
    return (f"Compiler check (do this before rewriting source): the target suggests {' '.join(fp_fingerprints.flipped(flags))} "
            f"rather than this function's flags, because {why}. Judge your C under those flags with compiler_experiments; "
            "an exact result there is applied for this function only.")


def unoptimised_hint(arch, own, code, big_endian=True) -> str:
    """One line for an open function's brief when its target looks unoptimised and its profile optimises, or ''. The
    probe judges every -O level by itself, but an agent writes C first: a startup function sat at 1510 under `-O1`
    through two dozen attempts, and its plain C was exact under `-O0`. MIPS GCC only (IDO frames differ)."""
    flags = list(own.get('flags') or ())
    levels = [f for f in flags if re.fullmatch(r'-O[123s]?', f)]
    if arch != 'mips' or own.get('cmd') or not levels or not own.get('toolchain') \
            or own['toolchain'].startswith('ido-') or not keeps_frame_pointer(words_of(bytes(code or b''), big_endian)):
        return ''
    unoptimised = ' '.join('-O0' if f in levels else f for f in flags)
    return (f"Compiler check (do this before rewriting source): the target copies $sp into $fp, as unoptimised code "
            f"does. Write plain C (no do-while fences or padding) and judge it with compiler_experiments under "
            f"{unoptimised}; an exact result there is applied for this function only.")


def ido_release_hint(arch, own, code, big_endian=True) -> str:
    """One line for an open function's brief when its target shows the other IDO release's habits, or ''. No C written
    under the wrong release looks right, so scores never point there: a counter loop was 0 under 5.3 and 4,250 under 7.1
    after 47 attempts."""
    from . import ido_releases
    if arch == 'mips' and (tabled := ido_releases.tabled_cxx(own, code, big_endian)):
        return (f"Compiler check (do this before rewriting source): the target was most likely built as C++, not with {own['toolchain']}: "
                f"{ido_releases.TABLED_WHY}. Write it as a C++ method and judge it with compiler_experiments under "
                f"{' or '.join(p['toolchain'] for p in tabled)} {' '.join(tabled[0]['flags'])}; an exact result there is "
                f"applied for this function only.")
    if arch != 'mips' or (other := ido_releases.other_release(own, code, big_endian)) is None:
        return ''
    return (f"Compiler check (do this before rewriting source): the target was built with {other['toolchain']}, not "
            f"{own['toolchain']}: {ido_releases.why(code, big_endian)}. Write plain C (no fences or padding tuned for the "
            f"current compiler) and judge it with compiler_experiments under {other['toolchain']} "
            f"{' '.join(other['flags'])}; an exact result there is applied for this function only.")


def class_table_hint(net, proj, fn, own) -> str:
    """One line for an open function's brief when a matched C++ method is in its class table, or ''."""
    from . import class_table_profiles
    found = class_table_profiles.candidates(class_table(net, proj, fn, own))
    if not found:
        return ''
    profile, why = found[0]
    return (f"Compiler check (do this before rewriting source): this may be a C++ method: {why}. Write it as one and judge it "
            f"with compiler_experiments under {profile['toolchain']} {' '.join(profile['flags'])}, and "
            f"{'without' if class_table_profiles.MULTIPLY in profile['flags'] else 'with'} {class_table_profiles.MULTIPLY}; "
            f"an exact result there is applied for this function only. Plain C in such a table matched too, so go by the scores.")


def ido_isa_hint(arch, own, code, big_endian=True) -> str:
    """One line for an open function's brief when its target was built for the other MIPS instruction set than its IDO
    flags name, or ''. In a game whose default is `-O2 -mips2`, 565 of 852 open functions had `-mips1` code: no C written
    under the default can be exact there, and the brief said nothing."""
    from . import opt_levels
    if arch != 'mips' or own.get('cmd') or not own.get('toolchain'):
        return ''
    flags = opt_levels.ido_isa(own['toolchain'], own.get('flags') or (), words_of(bytes(code or b''), big_endian))
    if flags is None:
        return ''
    tell = ('it has a nop after a load, which IDO writes only for MIPS I' if '-mips1' in flags else
            'it uses loaded values at once or has MIPS II instructions')
    return (f"Compiler check (do this before rewriting source): the target was built {'-mips1' if '-mips1' in flags else '-mips2'} "
            f"({tell}), not with this function's flags. Judge your C with compiler_experiments under {' '.join(flags)}, and "
            f"with -O1, -O2 and -g3 there; an exact result is applied for this function only.")


def unscheduled_hint(arch, own, code, big_endian=True) -> str:
    """One line for an open function's brief when its target's prologue was not scheduled and its profile schedules
    it, or ''. The probe judges -O1 by itself, but only in a pass over C that exists: a saved C at 5112 under the
    project's `-O2` scored 107 under `-O1`, and plain C was exact there. MIPS GCC only."""
    flags = list(own.get('flags') or ())
    levels = [f for f in flags if re.fullmatch(r'-O[23s]', f)]
    if arch != 'mips' or own.get('cmd') or not levels or '-fno-schedule-insns2' in flags \
            or not str(own.get('toolchain') or '').startswith('gcc-') \
            or not saves_before_parameter_moves(words_of(bytes(code or b''), big_endian)):
        return ''
    lowered = ' '.join('-O1' if f in levels else f for f in flags)
    return (f"Compiler check (do this before rewriting source): the prologue stores every saved register before it "
            f"copies the parameters into them, as code built without GCC's second scheduler does. Write plain C and "
            f"judge it with compiler_experiments under {lowered} (or the current flags with -fno-schedule-insns2); an "
            f"exact result there is applied for this function only.")


def refuted_hint(console, arch, own, code, big_endian=True) -> str:
    """One line for an open function's brief when its target shows that its profile's compiler did not build it (a
    console hint marked `refuted`), or ''. C tuned under the wrong compiler does not carry over, and the scores do not
    say so: the saved C often looks as close under either."""
    if own.get('cmd') or not own.get('toolchain') or not code:
        return ''
    facts = Facts(own={'toolchain': own['toolchain'], 'flags': list(key(own)[1])},
                  words=words_of(bytes(code), big_endian), arch=arch, big_endian=big_endian)
    hints = [hint for hint in console.profile_probes(facts) if hint.get('refuted')]
    if not hints:
        return ''
    profiles = ', then '.join(f"{hint['toolchain']} {' '.join(hint['flags'])}" for hint in hints)
    return (f"Compiler check (do this before rewriting source): the target was most likely not built with "
            f"{own['toolchain']}: {hints[0]['why']}. Write plain C (no fences or padding tuned for the current compiler) "
            f"and judge it with compiler_experiments under {profiles}; an exact result there is applied for this function only.")


def neighbour_profile_hint(net, proj, cfg, fn, own) -> str:
    """One line for an open function's brief when most of its matched neighbours were built with another profile, or ''.

    The probe judges that profile on the saved C and the draft, and says nothing when neither gets closer. But C tuned
    for the function's own settings is the wrong shape under the others: in a game built `-O2` by default, three
    functions sat at 130 and 445 with do-while fences and a padding array until plain C was written under the `-O1` of
    their neighbours, which was exact. So the agent is told before it writes, whatever the scores say."""
    from . import profile_detection
    mine = key(own)
    if own.get('cmd') or not own.get('toolchain'):
        return ''
    votes, read, left_out = profile_detection.deciding_neighbours(net, proj, cfg, fn)
    for other, count in votes.most_common(1):
        if other != mine and count >= NEIGHBOUR_MIN and count >= read * NEIGHBOUR_SHARE:
            flags = ' '.join(other[1])
            more = f"; {left_out} more match at the project default and decide nothing" if left_out else ""
            return (f"Compiler check (do this before rewriting source): {count} of its {read} nearest matched neighbours "
                    f"that decide were built with {other[0]} {flags}{more}, not this function's flags. "
                    "C tuned for the current flags "
                    "(do-while fences, padding arrays, goto tails) usually does not carry over: write plain C and judge "
                    "it with compiler_experiments under those flags; an exact result there is applied for this function "
                    "only.")
    return ''


def neighbour(facts) -> list[dict]:
    """The profile most of the nearest matched functions were built with, when it is not this function's own: the
    address stretch a library or a module sits in (the matched audio code around an open function)."""
    mine = key(facts.own)
    out = []
    for other, count in facts.votes.most_common():
        if other != mine and count >= NEIGHBOUR_MIN and facts.read and count >= facts.read * NEIGHBOUR_SHARE:
            out.append(probe({'toolchain': other[0], 'flags': list(other[1])}, 'neighbours',
                             f'{count} of its {facts.read} nearest matched neighbours were built with it'))
    return out


def project_common(facts) -> list[dict]:
    """The per-function profiles most functions of the whole project were proven under, wherever they sit. A game whose
    default is `-O2` had a module's worth of `-O1` functions with no neighbour matched yet and nothing in their code
    that a rule reads: a dozen near-misses of 5-250 under their own settings were exact under it, several with the
    machine draft or the repairs alone."""
    mine = key(facts.own)
    used = [(other, count) for other, count in facts.common.most_common() if other != mine and count >= COMMON_MIN]
    return [probe({'toolchain': other[0], 'flags': list(other[1])}, 'project',
                  f'{count} functions of this project were built with it') for other, count in used[:COMMON_PROBES]]


def project_default_twins(own, default) -> list[list[str]]:
    """The project's IDO flags with `-g3`, for a function that was moved to another maker's compiler; else [].

    The -O levels are those of the function's own compiler, so once a function had left IDO nothing judged IDO's `-g3`
    for it. A 7-instruction setter scored 160 at the project's `-O2` and 10 under a GCC, which put its constant in `$v0`
    where IDO uses `$t6`: the GCC profile was kept, and the saved C was exact as it stood under IDO's `-g3`."""
    from . import opt_levels
    if not default or default.get('cmd') or not default.get('toolchain') \
            or opt_levels.family(default['toolchain']) != 'ido' or opt_levels.family(own['toolchain']) == 'ido':
        return []
    flags = key(default)[1]
    return [v for v in opt_levels.variants(default['toolchain'], flags) if '-g3' in v]


def project_default(console, facts) -> list[dict]:
    """The project's own compiler, for a function that was moved to another one: the default as it stands, unless a
    console hint says the target refutes it, and its IDO `-g3` twins.

    Such a function was never judged under the default again though its C had changed since. An N64 game's message handler
    stayed at 545 under KMC GCC 2.7.2 while the same C was 420 under the project's SN compiler, 10 with its fence opened
    and exact one library repair later. Of 60 such near-misses of N64 games, 5 were closer under the default as they
    stood. One compile for each text the pass has."""
    default = _shown_isa(facts.default, facts.words)
    if not default or default.get('cmd') or not default.get('toolchain'):
        return []
    out = []
    plain = {'toolchain': default['toolchain'], 'flags': list(key(default)[1])}
    if plain['toolchain'] != facts.own['toolchain'] and not any(
            hint.get('refuted') for hint in console.profile_probes(replace(facts, own=plain))):
        out.append(probe(plain, 'project_default', "the project's own compiler, which this function was moved off"))
    return out + [probe({'toolchain': facts.default['toolchain'], 'flags': flags}, 'project_default',
                  "the project's own compiler with -g3: this function was moved to another compiler, whose levels leave it out")
            for flags in project_default_twins(facts.own, default)]


def searched_flags(own, default, common) -> list[str]:
    """The `-fno-*` and `-ffast-math` options a function's own profile adds to the project's flags of the same compiler,
    when fewer than COMMON_MIN functions share that profile; else [].

    Such options usually come from a flag search on C that was wrong, and stay when the C is rewritten. An N64 function
    stood at 40 under `-ffast-math -fno-expensive-optimizations -fno-strength-reduce` while its plain typed C was exact
    under the project's flags. They can be right too (some 220 matched functions have one so), so this only says what to
    judge as well. A profile many functions share is a library's or a module's own."""
    if not default or default.get('cmd') or own.get('cmd') or not own.get('toolchain') \
            or own['toolchain'] != default.get('toolchain') or common.get(key(own), 0) >= COMMON_MIN:
        return []
    usual = set(key(default)[1])
    return [f for f in key(own)[1] if f not in usual and (f.startswith('-fno-') or f == '-ffast-math')]


def searched_flags_dropped(facts) -> list[dict]:
    """The function's own flags without `searched_flags`."""
    added = searched_flags(facts.own, facts.default, facts.common)
    return [probe({'toolchain': facts.own['toolchain'], 'flags': [f for f in key(facts.own)[1] if f not in added]}, 'searched_flags',
                  f"{' '.join(added)} is this function's own, not the project's: a flag search may have put it there for other C")] \
        if added else []


def searched_flags_hint(own, cfg) -> str:
    """One line for an open function's brief when its flags differ from the project's that way, or ''."""
    common = Counter(key(p) for p in (cfg.get('function_compilers') or {}).values() if p.get('toolchain'))
    added = searched_flags(own, cfg.get('compiler'), common)
    if not added:
        return ''
    plain = ' '.join(f for f in key(own)[1] if f not in added)
    return (f"Flags differ from the project's: {' '.join(added)} is set for this function only, perhaps by a flag search on "
            f"earlier C. Judge rewritten C with compiler_experiments under {own['toolchain']} {plain} as well.")


def _shown_isa(profile, words):
    """`profile` with the instruction set the target's code shows, when it is IDO's and names the other (opt_levels.ido_isa)."""
    from . import opt_levels
    if not profile or profile.get('cmd') or not profile.get('toolchain'):
        return profile
    flags = opt_levels.ido_isa(profile['toolchain'], profile.get('flags') or (), words)
    return {**profile, 'flags': flags} if flags else profile


def target_signs(facts) -> list[dict]:
    """The profiles the target's own code points to (ido_releases): the other IDO release when it shows that release's
    habits, and NCC for C++-looking code or a method in a matched one's class table. A `lead`: judged before anything that only the neighbours or the project
    suggest, and searched when closer."""
    from . import class_table_profiles, cpp_adapt, ido_releases
    if facts.arch != 'mips' or facts.own.get('cmd'):
        return []
    cfg = {'compiler': facts.default, 'function_compilers': {str(i): {'toolchain': t} for i, (t, _) in enumerate(facts.common)}}
    found = ido_releases.candidates(cfg, facts.own, facts.code, facts.big_endian)
    if not any(p['toolchain'] == ido_releases.NCC for p, _ in found):
        if why := ido_releases.draft_cxx_why(facts.own, facts.code, facts.rows, facts.source, facts.big_endian):
            found.append(({'toolchain': ido_releases.NCC, 'flags': facts.own['flags']}, why))
    found = [*class_table_profiles.candidates(facts.class_table), *found]
    return [{**probe(profile, 'ido_release', why), 'lead': True,
             # under the C++ front end the repair children are judged too: the unit's C++ rewrite is one of them
             **({'children': CXX_CHILDREN} if cpp_adapt.applies(profile['toolchain']) else {})}
            for profile, why in found]


def plan(console, facts) -> list[dict]:
    """The profiles worth one judge compile each, in the order to judge them: [{toolchain, flags, family, why}]. Empty
    when nothing in the target points anywhere. Never the function's own profile, never one that isn't installed."""
    seen = {key(facts.own)}
    chosen = []
    hints = console.profile_probes(facts)
    # a console's `lead` hint is a tell that settles the compiler's build outright (an `ldc1` and the assembler that
    # writes it): judged before the flag variants of the function's own compiler, which cannot fix a missing build
    ordered = [*target_signs(facts), *adjacent(facts), *neighbour(facts), *searched_flags_dropped(facts), *project_default(console, facts), *(h for h in hints if h.get('lead')), *mips_gcc(facts), *(h for h in hints if not h.get('lead')),
               *project_common(facts)]
    for item in ordered:
        k = key(item)
        if k in seen or not facts.ready(item['toolchain']):
            continue
        seen.add(k)
        chosen.append(item)
    return chosen[:MAX_PROBES]


def level_probes(facts) -> list[dict]:
    """The function's own flags at each other -O level of its compiler: no evidence needed, and on every processor.

    An IDO function whose code shows the other instruction set is judged under that one, at its own level first: with the
    one its flags name nothing is exact. Five near-misses of 160 and 200 in one game were `-mips1` functions on a `-mips2` profile,
    a `nop` short whatever the level, and exact as they stood under `-mips1 -g3`."""
    from . import opt_levels
    own = facts.own
    if own.get('cmd') or not own.get('toolchain') or not facts.ready(own['toolchain']):
        return []
    shown = _shown_isa(own, facts.words) if facts.arch == 'mips' else own
    flag_sets = opt_levels.variants(shown['toolchain'], shown['flags'])
    why = 'another optimisation level of its compiler'
    if shown is not own:
        flag_sets, why = [shown['flags'], *flag_sets], "the target's loads show the other MIPS instruction set"
    out = [probe({'toolchain': own['toolchain'], 'flags': flags}, 'level', why) for flags in flag_sets]
    other = opt_levels.ido_unshown_isa(own['toolchain'], own.get('flags') or (), facts.words) if facts.arch == 'mips' else None
    if other:
        # at the function's own level, after its -g3 twin
        at = 1 if flag_sets and flag_sets[0] == opt_levels.ido_debug_twin(own['flags']) else 0
        item = probe({'toolchain': own['toolchain'], 'flags': other}, 'level',
                     'the target does not show that its flags name the right MIPS instruction set')
        if '-mips3' not in own['flags']:
            item['ido_isa_sibling'] = True
        out.insert(at, item)
    return out


def with_levels(planned, levels) -> list[dict]:
    """The evidence's strongest first (the neighbours' vote, a console's settling hint), then the levels, then the rest:
    a profile in both is judged once, where it comes first."""
    first = [p for p in planned if p.get('lead') or p['family'] == 'neighbours']
    siblings = {key(item) for item in levels if item.get('ido_isa_sibling')}
    out, seen = [], set()
    for item in [*first, *levels, *planned]:
        profile = key(item)
        if profile not in seen:
            seen.add(profile)
            out.append({**item, 'ido_isa_sibling': True} if profile in siblings else item)
    return out


# (a closer neighbours profile is adopted outright: adopt_neighbours)
# (`fp` and `small_data`: a float leaf scored 35 under its own register file and 20 under -mfp32, two repairs from
# exact there, and only ever got a note)
# (`sibling_agbcc`: saved bests went from 965 to 250 under old_agbcc -O1, a long way from exact and worth repairing there)
CLIMB_FAMILIES = ('project', 'project_default', 'ido_release', 'fp', 'small_data', 'small_data_fp', 'reload_address', 'adjacent',
                  'sibling_agbcc')


def climb_keys(planned, levels) -> set:
    """The profiles a clearly closer score is searched under: every -O level, and the project's most used profiles. An IDO game whose default is 7.1 had 90 functions proven under 5.3, and over twenty open near-misses
    scored 2-10 under 5.3 against 30-215 under their own settings; the probe only noted them, since a profile other
    than a level was never searched, and the C that is exact under 5.3 is spelled differently from the 7.1 best.

    So are the project's own IDO flags with `-g3`, for a function that was moved to a GCC (project_default): five of one
    game's were 415 to 995 under the GCC, their machine drafts 110 to 607 under IDO's `-g3 -O1` and exact one to three
    repairs later. The probe judged the drafts there and only noted them."""
    return {key(item) for item in levels} | {key(item) for item in planned if item.get('family') in CLIMB_FAMILIES}


OTHER_LEVELS = 8  # the most compiles other_compiler_levels costs a function: four levels of two texts
REFUTED_SEARCHED = 2  # profiles searched under when the target refutes the function's own compiler


def refuted_lead(scores) -> list[dict]:
    """The entries to search under when the target shows that the function's own compiler did not build it (a console
    hint marked `refuted`): the closest text under each profile the hint named, the closest profile first. The saved C's
    score under the function's own settings is no measure there, since hardly any C is exact under them: a queue function's
    saved C scored 200 under KMC and 200 under the SN build it needed, where one array rewrite then made it exact."""
    best = {}
    for entry in scores:
        if entry.get('refuted') and entry['score'] is not None \
                and (key(entry) not in best or entry['score'] < best[key(entry)]['score']):
            best[key(entry)] = entry
    return sorted(best.values(), key=lambda entry: entry['score'])[:REFUTED_SEARCHED]


def other_compiler_levels(facts, planned, scores, own_score) -> list[dict]:
    """The other -O levels of the other compiler that came closest, when it is closer than the function's own settings
    or the target refutes those: a planned profile has the project's usual level, and the levels planned are those of the
    function's own compiler. A cosine of an SN GCC game was closer under KMC GCC 2.7.2 at -O2 (410) and stayed there for
    199 attempts; it was exact at that compiler's -O1. The first four levels, judged for the closest text there and the
    machine draft: OTHER_LEVELS compiles at most, and only for such a function."""
    from . import opt_levels
    others = [e for e in scores if e['score'] is not None and e['toolchain'] != facts.own['toolchain']]
    best = min(others, key=lambda e: e['score'], default=None)
    if best is None or not (best.get('refuted') or own_score is not None and best['score'] < own_score):
        return []
    judged = {key(item) for item in planned} | {key(facts.own)}
    return [{**probe({'toolchain': best['toolchain'], 'flags': flags}, 'other_level',
                     'another optimisation level of the other compiler that came closest'),
             **({'refuted': True} if best.get('refuted') else {})}
            for flags in opt_levels.variants(best['toolchain'], best['flags'])
            if key({'toolchain': best['toolchain'], 'flags': flags}) not in judged][:OTHER_LEVELS // 2]


def neighbour_lead_unadopted(scores, own_score, draft_own) -> list[dict]:
    """The entries to search under when the profile most of the function's matched neighbours use is clearly closer
    but was not adopted (adopt_neighbours: the project leaves compiler changes to review, or an agent held the
    function). Such a profile was only noted, never searched: an N64 bit-field setter scored 200 under its SN GCC
    2.8.1 neighbours' profile against 260 under its own, noted four times over ten days, and one library repair
    (store_tail_into_arms, or call_into_arms) made it exact there. The search proposes; only an exact, rechecked
    pair is applied, by the project's own rule (deep_profiles.probe)."""
    keys = {key(entry) for entry in scores if entry.get('family') == 'neighbours'}
    return closer_level(scores, keys, own_score, draft_own) if keys else []


def _closer_default(entry, own_score) -> bool:
    return (entry.get('family') == 'project_default' and not entry.get('draft') and not entry.get('source')
            and entry.get('score') is not None and entry['score'] < own_score)


def closer_level(scores, level_keys, own_score, draft_own) -> list[dict]:
    """The entries of `scores` worth searching under: those of the one level that is clearly closer, lowest score first,
    or []. Closer means at most NOTE_AT of the same text's score under the own settings (`own_score` for the saved C,
    `draft_own` for the draft), or at most NOTE_AT of the saved best."""
    ranked = []
    for entry in scores:
        if entry['score'] is None or key(entry) not in level_keys or own_score is None:
            continue
        reference = draft_own if entry.get('draft') else own_score
        # (the saved C was tuned under the compiler the function was moved to: any gain under the project's own counts. A
        # thread starter was 875 under KMC, 825 under the default, and exact there with one rule that left KMC at 1050.)
        below = entry['score'] <= own_score * NOTE_AT or _closer_default(entry, own_score)
        if not below and (reference is None or entry['score'] > reference * NOTE_AT):
            continue
        ranked.append(((not below, entry['score'] / max(1, reference or own_score), entry['score']), entry))
    if not ranked:
        return []
    best = key(min(ranked, key=lambda item: item[0])[1])
    return sorted((entry for _, entry in ranked if key(entry) == best), key=lambda entry: entry['score'])


# --- running it ---------------------------------------------------------------------------------------------------------

DRAFT_NEAR = 100  # a saved text this close (a few register rows, or one instruction) is worth a sibling build at once
DRAFT_PROBES = 3  # ... and at most this many of them
DRAFT_FAMILIES = ('adjacent', 'neighbours', 'project')


def near_draft_profiles(console, facts) -> list[dict]:
    """The few profiles worth a compile as soon as a draft lands near: the console's `quick` hints (a game's other
    builds of its compiler), then those its matched functions were built with."""
    hints = [hint for hint in console.profile_probes(facts) if hint.get('quick')]
    seen, out = {key(facts.own)}, []
    for item in [*hints, *adjacent(facts), *neighbour(facts), *project_common(facts)]:
        if (item.get('quick') or item.get('family') in DRAFT_FAMILIES) and key(item) not in seen \
                and facts.ready(item['toolchain']):
            seen.add(key(item))
            out.append(item)
    return out[:DRAFT_PROBES]


def run_near_draft(search, agent, proj, fn) -> bool:
    """Judge a near miss's saved C under the game's other profiles, before anyone works on it. True when one was exact
    (applied, or waiting on the project page, as `run` does).

    A game mixes compiler builds, and a draft that is exact under another one scores 10 under the project's: the whole
    probe (`run`) waits for every function's first draft, and agents took such functions before it reached them, to
    match them with no source change at all. Nothing is marked finished here, so that probe still runs in full; its
    scores are cached per (text, profile), so these compiles are not made twice."""
    from .. import consoles
    from . import deep_profiles, project_activity
    net = search.net
    source, score = fn['best_source'], fn['best_score']
    if not (source and fn['status'] == 'open' and score is not None and 0 < score <= DRAFT_NEAR
            and supported(net, proj) and project_activity.active(net, proj['slug'])):
        return False
    try:
        facts = gather(net, proj, fn, source)
        planned = near_draft_profiles(consoles.of(net.cfg(proj)), facts) if facts else []
    except Exception:  # noqa: BLE001 - a planning fault must never cost a draft its pass
        import logging
        logging.getLogger('decompdecomp').exception('near draft profile planning failed for %s', fn['name'])
        return False
    for item in planned:
        search.check()
        if search.limit - search.tested < RESERVE:
            break
        profile = {'toolchain': item['toolchain'], 'flags': item['flags']}
        if deep_profiles.probe(search, agent, proj, fn, source, profile, review_variants=False) == 0:
            return True
    return False


def supported(net, proj) -> bool:
    """A local ROM project; the room host owns a room's compiler settings, a project-mode build its files'."""
    from . import profile_detection
    return profile_detection.supported(net, proj)


def library_function(net, proj, fn) -> bool:
    """Library code by its name (libultra's own) or by library detection's finding."""
    row = dict(fn)
    if LIBRARY_NAME.match(row['name']):
        return True
    if json.loads(row.get('meta') or '{}').get('sdk_display'):
        return True
    try:
        from . import sdk_assembly
        return row['id'] in sdk_assembly.detected(net, proj)
    except Exception:  # noqa: BLE001 - library identity only adds trials
        return False


def gather(net, proj, fn, source, own=None) -> Facts | None:
    """The facts of one open function: its target, the diff of `source` under its own profile (one judge compile when
    no diff was kept), its library identity and its matched neighbours. None when it has no profile to compare with.
    `own`: judge it as built under that profile instead of the function's own (a benchmark of the rules on matched code)."""
    from ..project import compiler_for
    from . import profile_detection
    from .deep_profile_sweep import _ready
    cfg = net.cfg(proj)
    from . import repair_asm
    row = dict(fn)
    own = own or compiler_for(cfg, row['vram'], fn)
    if own.get('cmd') or not own.get('toolchain'):
        return None
    own = profile_detection._profile(own)
    arch = proj['arch'] if 'arch' in proj.keys() else 'mips'
    big = bool(proj['big_endian']) if 'big_endian' in proj.keys() else True
    votes, read = profile_detection.neighbours(net, proj, cfg, fn)
    common = Counter(key(p) for p in (cfg.get('function_compilers') or {}).values() if p.get('toolchain'))
    sdk = library_function(net, proj, row)
    context = net._context(proj['id'], row['unit']) if hasattr(net, '_context') else None
    return Facts(own=own, words=words_of(bytes(row.get('target') or b''), big), arch=arch, big_endian=big,
                 rows=profile_detection.saved_rows(net, proj, fn, own) if arch in ('mips', 'arm') else [],
                 name=row['name'], vram=row['vram'] or 0, sdk=sdk, votes=votes, read=read, common=common, ready=_ready,
                 asm=repair_asm.listing(net, proj, row), source=source, header=context['header'] if context else '',
                 default=cfg.get('compiler'), score=row.get('best_score'), code=bytes(row.get('target') or b''),
                 class_table=class_table(net, proj, fn, own),
                 adjacent=adjacent_profiles(net, proj, cfg, row))


def adjacent_profiles(net, proj, cfg, fn) -> tuple:
    """((name, toolchain, flags), ...) of the matched functions that stand right before and after `fn` in its unit: a
    wrapper built `-g3 -O3` on its own sat at 10 for 80 hours beside a sibling already matched under exactly that, while
    the neighbours' majority said `-g3 -O2`."""
    from ..project import compiler_for
    start, size = fn.get('vram'), fn.get('size')
    if not start or not size:
        return ()
    try:
        rows = net.project_store(proj['id']).all(
            "SELECT * FROM functions WHERE project_id=? AND unit=? AND status='matched' AND id!=? "
            "AND (vram+size BETWEEN ? AND ? OR vram BETWEEN ? AND ?) ORDER BY vram",
            proj['id'], fn['unit'], fn['id'], start - ADJACENT_GAP, start, start + size, start + size + ADJACENT_GAP)
    except Exception:  # noqa: BLE001 - it only adds trials
        return ()
    out = []
    for row in rows:
        profile = compiler_for(cfg, row['vram'], dict(row))
        if not profile.get('cmd') and profile.get('toolchain'):
            out.append((row['name'], profile['toolchain'], tuple(key(profile)[1])))
    return tuple(out)


def adjacent(facts) -> list[dict]:
    return [probe({'toolchain': toolchain, 'flags': list(flags)}, 'adjacent', f'{name}, right beside it, matched under it')
            for name, toolchain, flags in facts.adjacent]


def class_table(net, proj, fn, own) -> tuple | None:
    """class_table_profiles.neighbour, or None when the ROM can't be read: it only adds trials."""
    from . import class_table_profiles
    try:
        return class_table_profiles.neighbour(net, proj, fn, own)
    except Exception:  # noqa: BLE001 - as above
        return None


def neighbour_lead(net, proj, fn, own) -> tuple | None:
    """The profile most matched neighbours now use when it is not `own` (the probe's first candidate), or None.

    Part of a pass's marker: a function probed while its neighbours were still open, or built at the project default,
    has no record under the vote its neighbours later settle on (seven of eight hand matches in a KMC game needed only
    the `-g` their neighbours already used, and had been probed before those neighbours matched). Once the vote forms the
    pass runs again, once, for that one profile (the judge's cache covers the rest); a vote that never forms leaves the
    marker as it was."""
    try:
        from . import profile_detection
        votes, read = profile_detection.neighbours(net, proj, net.cfg(proj), fn)
    except Exception:  # noqa: BLE001 - the vote only decides whether to look again
        return None
    mine = key(own)
    for other, count in votes.most_common():
        if other != mine and count >= NEIGHBOUR_MIN and read and count >= read * NEIGHBOUR_SHARE:
            return other
    return None


def _kept_keys(attempt, words) -> set:
    """The planned profiles a kept attempt is judged under: its own, and the same with the instruction set the target
    shows. An attempt kept at 480 under `-O2 -mips1` was exact as it stood under `-O2 -mips2`, the only levels planned
    for that target, and sat unnoticed for three weeks."""
    if not attempt:
        return set()
    return {key(attempt), key(_shown_isa(attempt, words))}


def marker_lead(net, proj, fn, own):
    """What a pass's marker says besides its inputs: the neighbours' profile, that the project's `-g3` was planned
    (project_default_twins), and that the target shows another instruction set (opt_levels.ido_isa). Only functions it applies to are probed again for it, so no new SIGNATURE is needed."""
    lead = neighbour_lead(net, proj, fn, own)
    try:
        twins = project_default_twins(own, net.cfg(proj).get('compiler'))
    except Exception:  # noqa: BLE001 - it only decides whether to look again
        twins = []
    lead = (lead, 'project -g3') if twins else lead
    default = net.cfg(proj).get('compiler') or {}
    if default.get('toolchain') and not default.get('cmd') and default['toolchain'] != own.get('toolchain'):
        lead = (lead, 'project default')
    try:
        row = dict(fn)
        words = words_of(bytes(row.get('target') or b''), bool(dict(proj).get('big_endian', True)))
        shown = [_shown_isa(p, words) is not p for p in ([own, net.cfg(proj).get('compiler')] if twins else [own])]
        attempt = _kept_profile_attempt(net, proj, fn)
        switched = attempt is not None and _shown_isa(attempt, words) is not attempt
    except Exception:  # noqa: BLE001 - as above
        shown, switched = [], False
    lead = (lead, 'isa') if any(shown) else lead
    if stuck_abroad(default, own, dict(fn).get('best_score')):
        lead = (lead, 'abroad')
    try:
        from . import opt_levels
        unshown = opt_levels.ido_unshown_isa(own.get('toolchain') or '', own.get('flags') or (), words)
    except Exception:  # noqa: BLE001 - as above
        unshown = None
    if unshown and not own.get('cmd'):
        # Old passes only judged the source there. The sibling now also judges close repairs.
        if '-mips3' in own.get('flags', ()):
            lead = (lead, 'other isa')
        else:
            lead = (lead, 'other isa repairs')
            if stages_load_address(words):
                lead = (lead, 'staged load')
    lead = _target_lead(net, proj, own, words, lead) if words else lead
    # (the GBA's sibling compilers, consoles/gba/profile_probes.py: passes finished before they were planned look again)
    if own.get('toolchain') in ('agbcc', 'old_agbcc'):
        lead = (lead, 'gba siblings 4')  # (both builds at both levels, whatever the score)
    elif own.get('toolchain') in ('camelot-gcc', 'gcc-3.0-gba'):
        lead = (lead, 'gba siblings 3')
    # (a method whose class-table neighbour matched as C++ since, or that was probed before tables were read)
    mine = key(own)
    if others := [(t, f) for _, t, f in adjacent_profiles(net, proj, net.cfg(proj), dict(fn)) if (t, f) != mine]:
        lead = (lead, 'adjacent', *others)
    lead = (lead, 'class table', *key(beside[0])) if (beside := class_table(net, proj, fn, own)) else lead
    return (lead, 'kept isa') if switched else lead


def _target_lead(net, proj, own, words, lead):
    """`lead` with what newer rules read in the target's code, so that passes finished before them are made again for
    the functions they apply to and no others: a console hint that refutes the function's own compiler, doubles in
    register pairs under `-mfp64`, a C++ function with a four-entry jump table, and moves written as `daddu` (the
    split-addresses build of gcc-2.8.1-pm)."""
    from .. import consoles
    from . import fp_fingerprints, ido_releases
    try:
        big = bool(dict(proj).get('big_endian', True))
        profile = {'toolchain': own.get('toolchain') or '', 'flags': list(key(own)[1])}
        hints = consoles.of(net.cfg(proj)).profile_probes(Facts(own=profile, words=words, big_endian=big))
        refuted = sorted(key(hint) for hint in hints if hint.get('refuted'))
        code = b''.join(word.to_bytes(4, 'big' if big else 'little') for word in words)
        tabled = bool(ido_releases.tabled_cxx(profile, code, big))
        pairs = fp_fingerprints.mode(profile['flags']) == '64' and fp_fingerprints.doubles_in_pairs(code, big)
    except Exception:  # noqa: BLE001 - it only decides whether to look again
        return lead
    lead = (lead, 'refuted', *refuted) if refuted else lead
    lead = (lead, 'split moves') if any(h['family'] == 'gcc281_split_addresses' for h in hints) else lead
    lead = (lead, 'tabled c++') if tabled else lead
    return (lead, 'double pairs') if pairs else lead


def marker_key(net, fn, source, own, lead=None) -> str:
    from . import agent_tokens
    scope = agent_tokens.target_scope(net, {**dict(fn), 'best_source': source}, '')
    basis = (scope, source, key(own)) + ((lead,) if lead else ())
    return SIGNATURE + hashlib.sha256(repr(basis).encode()).hexdigest()


def finished(net, proj, fn, source, own) -> dict | None:
    """The record of a complete pass over this saved C and these build inputs, or None."""
    found = net.project_store(proj['id']).one('SELECT feedback FROM reuse_trials WHERE function_id=? AND signature=?',
                                              fn['id'], marker_key(net, fn, source, own, marker_lead(net, proj, fn, own)))
    try:
        record = json.loads(found['feedback']) if found else None
    except (TypeError, ValueError):
        return None
    return None if record and (_lacks_other_levels(record, own) or _lacks_newer_leads(record)) else record


def _lacks_newer_leads(record) -> bool:
    """Whether a pass recorded before them would now go on: a floating-point flip that was closer (second_cse_after_fp),
    or the project's own compiler closer by less than NOTE_AT (closer_level)."""
    own_score = record.get('own_score')
    if not isinstance(own_score, int):
        return False
    probes = record.get('probes') or ()
    # (a near-exact profile now gets its repair children, and a closer register file or small-data threshold is searched)
    if not record.get('near') and near_profile(probes, own_score) \
            or not record.get('lead') and any(e.get('family') in ('fp', 'small_data', 'small_data_fp', 'reload_address', 'adjacent') and e.get('score') is not None
                                              and e['score'] <= own_score * NOTE_AT for e in probes):
        return True
    if record.get('second_cse'):
        return False
    return any(entry.get('family') == 'fp' and entry.get('score') is not None and entry['score'] < own_score
               or not record.get('lead') and _closer_default(entry, own_score) for entry in record.get('probes') or ())


def _lacks_other_levels(record, own) -> bool:
    """Whether a pass recorded before other_compiler_levels found another compiler closer: only those are probed again
    for it (the pairs they judged come from the judge's cache)."""
    if record.get('other_levels') or not isinstance(record.get('own_score'), int):
        return False
    return any(entry.get('score') is not None and entry['score'] < record['own_score']
               and entry.get('toolchain') != own['toolchain'] for entry in record.get('probes') or ())


def pending(net, proj, fn) -> bool:
    """Whether this open function's saved C has not had its probe (or a closer level still waits to be searched): what
    a Deep Permuter pass asks about a function it would otherwise skip as already finished."""
    from ..project import compiler_for
    from . import deep_permuter, opt_levels
    try:
        if not supported(net, proj) or fn['status'] != 'open' or not fn['best_source'] or fn['best_score'] is None:
            return False
        own = compiler_for(net.cfg(proj), fn['vram'], fn)
        if own.get('cmd') or not own.get('toolchain') or not opt_levels.variants(own['toolchain'], own['flags']):
            return False
        record = finished(net, proj, fn, deep_permuter._candidate_source(fn, fn['best_score']),
                          {'toolchain': own['toolchain'], 'flags': own['flags']})
    except Exception:  # noqa: BLE001 - a function that can't be asked about is left to its next full pass
        return False
    return record is None or bool(record.get('lead') and not record.get('searched'))


_C_BUILTIN_TYPES = frozenset({
    'u8', 's8', 'u16', 's16', 'u32', 's32', 'u64', 's64', 'f32', 'f64',
    'char', 'short', 'int', 'long', 'unsigned', 'signed', 'float', 'double', 'void',
    'M2C_UNK', 'M2C_UNK8', 'M2C_UNK16', 'M2C_UNK32',
})
_C_KEYWORDS = frozenset({
    'if', 'else', 'for', 'while', 'do', 'switch', 'case', 'default', 'break', 'continue', 'return',
    'goto', 'sizeof', 'struct', 'union', 'enum', 'typedef', 'extern', 'static', 'const', 'volatile',
    'register', 'inline', 'NULL', 'TRUE', 'FALSE', 'true', 'false',
})


def complete_draft_externs(net, proj, fn, draft: str, header: str) -> str:
    """Synthesize fallback `extern` declarations for undeclared `D_...` or project data symbols referenced in `draft`
    so `m2c` drafts with missing globals can compile and be judged under alternate `-O` levels."""
    from decomprepair.csource import _blank, find

    from .global_types import declaration_text
    from .polish_scaffolding import DECLARATION, DECLARED, PRELUDE

    if not draft:
        return draft
    span = find(draft, fn['name'])
    if not span:
        return draft
    clean = _blank(draft)
    opening = clean.find('{', span[0], span[1])
    if opening < 0:
        return draft

    combined_head = _blank(header or '') + '\n' + clean[:span[0]]
    declared = {
        m[1] or m[2]
        for line in DECLARATION.findall(combined_head)
        for m in [DECLARED.search(line)]
        if m and (m[1] or m[2])
    }
    declared |= set(re.findall(r'^\s*#\s*define\s+([A-Za-z_]\w*)', (header or '') + '\n' + draft[:span[0]], re.M))
    known_types = set(_C_BUILTIN_TYPES) | set(
        re.findall(r'\btypedef\b[^;{}]*?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*;', combined_head)
    )

    sig_m = re.search(r'\(([^{};]*)\)\s*$', clean[span[0]:opening])
    params = {
        m[1]
        for part in (sig_m[1].split(',') if sig_m else ())
        for m in [re.search(r'([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*$', part.strip())]
        if m and part.strip() not in ('', 'void')
    }
    body = clean[opening:span[1]]
    locals_decl = set(
        re.findall(
            r'(?:^|[;{}])\s*(?:(?:const|volatile|register|unsigned|signed|struct|union|enum)\s+)*'
            r'[A-Za-z_]\w*(?:\s*\*+\s*|\s+)([A-Za-z_]\w*)\s*(?=[;=\[,])',
            body,
        )
    )
    skip = declared | known_types | params | locals_decl | _C_KEYWORDS | {fn['name']}

    candidates: list[str] = []
    seen: set[str] = set()
    for hit in re.finditer(r'\b([A-Za-z_]\w*)\b', body):
        ident = hit[1]
        if ident in skip or ident in seen or ident.startswith('M2C_'):
            continue
        before = body[:hit.start()].rstrip()
        after = body[hit.end():].lstrip()
        if before.endswith(('.', '->')) or after.startswith(('(', ':')):
            continue
        seen.add(ident)
        candidates.append(ident)
    if not candidates:
        return draft

    sym_types: dict[str, str] = {}
    try:
        store = net.project_store(proj['id']) if hasattr(net, 'project_store') else None
        if store is not None and hasattr(store, 'all'):
            placeholders = ','.join('?' for _ in candidates)
            rows = store.all(
                f"SELECT name, c_type FROM symbols WHERE project_id=? AND kind<>'func' AND name IN ({placeholders})",
                proj['id'], *candidates,
            )
            sym_types = {r['name']: (r['c_type'] or '').strip() for r in (rows or ())}
    except Exception:  # noqa: BLE001 - fallback heuristics handle missing symbol stores
        sym_types = {}

    extern_lines: list[str] = []
    fallback_scalar = 'M2C_UNK' if 'M2C_UNK' in draft else 's32'
    for ident in candidates:
        is_d_sym = bool(re.fullmatch(r'D_[0-9A-Fa-f]{6,16}', ident))
        if not is_d_sym and ident not in sym_types:
            continue
        c_type = sym_types.get(ident) or ''
        base_words = [w for w in re.findall(r'[A-Za-z_]\w*', re.sub(r'\[[^\]]*\]', '', c_type))
                      if w not in {'const', 'volatile', 'struct', 'union', 'enum', 'unsigned', 'signed'}]
        if c_type and all(w in known_types for w in base_words):
            extern_lines.append(f'extern {declaration_text(c_type, ident)};')
        elif re.search(rf'\b{re.escape(ident)}\s*\[', body):
            extern_lines.append(f'extern u8 {ident}[];')
        elif re.search(rf'\*\s*{re.escape(ident)}\b|\b{re.escape(ident)}\s*->', body):
            extern_lines.append(f'extern u8 *{ident};')
        else:
            extern_lines.append(f'extern {fallback_scalar} {ident};')
    if not extern_lines:
        return draft

    prelude = PRELUDE.search(draft[:span[0]])
    insert_at = prelude.end() if prelude else 0
    block = '\n'.join(extern_lines) + '\n'
    if insert_at and not draft[:insert_at].endswith('\n'):
        block = '\n' + block
    return draft[:insert_at] + block + draft[insert_at:]


def plain_form(source, name, header) -> str | None:
    """The saved C with its one-shot fences opened and its scaffolding stripped, or None when it has none.

    A search keeps a `do { } while (0)` because it hides a difference between two builds of a compiler, and under the
    right build the same fence is the difference. An N64 function scored 30 under SN GCC 2.7.2's 0004 build with one
    fence around a pointer store; the project's other build (0006) was probed and scored 30 too, so nothing followed.
    Without the fence it is 120 under 0004 and exact under 0006: neither step alone looked closer."""
    try:
        from decomprepair import scaffold_strip
        plain = scaffold_strip.plain(source, name, header)
    except Exception:  # noqa: BLE001 - one more text to judge: without it the pass goes on as before
        return None
    return plain if plain and plain.strip() != source.strip() else None


def _kept_profile_attempt(net, proj, fn) -> dict | None:
    try:
        from . import profile_attempts
        return profile_attempts.closer(net, proj, fn)
    except Exception:  # noqa: BLE001 - unit stubs without SQLite tables have no kept attempt
        return None


def draft_under_own(search, agent, proj, fn, draft, own) -> int | None:
    """The draft's score under the function's own settings: what its score at another level is compared with."""
    from ..network import NetworkError
    from ..toolchains import ToolchainError
    from . import ido_compat
    net = search.net
    if not hasattr(net, '_judge_with'):
        return None
    search.check()
    search.tested += 1
    try:
        draft = ido_compat.adapted(own['toolchain'], draft)
        from . import native_profile_judge
        if (native := native_profile_judge.score(net, fn, own, draft)) is not None:
            return native
        exact, diff, _ = net._judge_with(proj, fn, own['toolchain'], list(own['flags']), draft)
        if exact:  # (the ordinary recheck and save: a draft that matches as it is)
            net.try_quietly(agent, proj, fn, draft, exact_only=True)
            return 0
    except (NetworkError, ToolchainError) as error:
        search.log(f'The machine draft could not be judged under its own settings: {error}')
        return None
    return max(1, diff.score) if diff is not None else None


def run(search, agent, proj, fn, source, *, climb=True) -> bool:
    """Judge `source` and the machine draft under the planned profiles, and with `climb` search under a clearly closer
    -O level. True when one was exact (applied, or the exact pair is waiting on the project page: the search says
    which). Compiles count against the search's own allowance and stop with its Stop."""
    from .. import consoles
    from . import deep_profiles, library_units, project_activity, sdk_sample_starts
    from .function_names import canonical_source
    net = search.net
    if not (supported(net, proj) and source and fn['status'] == 'open' and project_activity.active(net, proj['slug'])):
        return False
    console = consoles.of(net.cfg(proj))
    try:
        facts = gather(net, proj, fn, source)
    except Exception:  # noqa: BLE001 - a planning fault must never stand between a function and its search
        import logging
        logging.getLogger('decompdecomp').exception('profile probe planning failed for %s', fn['name'])
        return False
    if facts is None:
        return False
    # (before the finished mark: a unit's verdicts are cached on their own, and nearly every function has none)
    if library_units.run(search, agent, proj, fn, source, facts.header, facts.own):
        return True
    if sdk_sample_starts.run(search, agent, proj, fn, facts.own):
        return True
    try:
        before = finished(net, proj, fn, source, facts.own)
        if before is not None and not (climb and before.get('lead') and not before.get('searched')):
            return False
        levels = level_probes(facts) if hasattr(net, '_judge_with') else []  # (an engine with a judge)
        planned = with_levels(plan(console, facts), levels)
        level_keys = climb_keys(planned, levels)
    except Exception:  # noqa: BLE001 - a planning fault must never stand between a function and its search
        import logging
        logging.getLogger('decompdecomp').exception('profile probe planning failed for %s', fn['name'])
        return False
    if not planned:
        return False
    seed = fn['seed'] if 'seed' in fn.keys() else None
    draft = complete_draft_externs(net, proj, fn, canonical_source(fn, seed), facts.header) if seed else None
    if draft and draft.strip() == source.strip():
        draft = None
    kept_attempt = _kept_profile_attempt(net, proj, fn)
    kept_keys = _kept_keys(kept_attempt, facts.words if facts.arch == 'mips' else [])
    plain = plain_form(source, fn['name'], facts.header)
    if plain and draft and plain.strip() == draft.strip():
        plain = None
    previous, search.phase = search.phase, 'profile probes'
    search.log(f'Profile probe: {len(planned)} per-function profile(s): '
               + '; '.join(f"{p['toolchain']} {' '.join(p['flags'])} ({p['family']})" for p in planned) + '.')
    scores, complete, matched = [], False, False  # (finished only when the loop below ends: a Stop or a spent allowance raises past it)
    draft_own, record, record_near = None, {}, False
    try:
        from . import ido_compat, native_profile_judge
        # the saved C (and the machine draft, and the attempt kept under a profile) under every planned profile, judged at once by the gateway
        wanted = []
        for item in planned:
            profile = {'toolchain': item['toolchain'], 'flags': item['flags']}
            for text in (source, plain if item['toolchain'] != facts.own['toolchain'] else None, draft,
                         kept_attempt['source'] if key(item) in kept_keys else None):
                if text:
                    wanted.append((profile, ido_compat.adapted(profile['toolchain'], text)))
        native_profile_judge.prefetch(net, fn, wanted)
        for item in planned:
            search.check()
            if search.limit - search.tested < RESERVE:
                search.log('Profile probe stopped: the compile allowance is spent. A later pass tries the rest.')
                break
            profile = {'toolchain': item['toolchain'], 'flags': item['flags']}
            score = deep_profiles.probe(search, agent, proj, fn, source, profile, scored=True, review_variants=False)
            if score == 0:
                matched = True
                return True
            scores.append({**item, 'score': score})
            if plain and item['toolchain'] != facts.own['toolchain'] and search.limit - search.tested >= RESERVE:
                search.check()
                stripped = deep_profiles.probe(search, agent, proj, fn, plain, profile, scored=True, review_variants=False)
                if stripped == 0:
                    matched = True
                    return True
                if stripped is not None:
                    scores.append({**item, 'score': stripped, 'source': plain, 'plain': True})
            if (key(item) in kept_keys
                    and kept_attempt.get('source', '').strip() not in {source.strip(), (draft or '').strip()}
                    and search.limit - search.tested >= RESERVE):
                search.check()
                kept_score = deep_profiles.probe(search, agent, proj, fn, kept_attempt['source'], profile,
                                                 scored=True, review_variants=False)
                if kept_score == 0:
                    matched = True
                    return True
                if kept_score is not None:
                    scores.append({**item, 'score': kept_score, 'source': kept_attempt['source'], 'kept': True})
            if draft and search.limit - search.tested >= RESERVE:
                # the machine draft under the same profile: a sweep of one KMC game's open functions found 26 of the 64
                # that score at most half as much under -O1 through their draft, not their saved C
                search.check()
                drafted = deep_profiles.probe(search, agent, proj, fn, draft, profile, scored=True, review_variants=False)
                if drafted == 0:
                    matched = True
                    return True
                if drafted is not None:
                    scores.append({**item, 'score': drafted, 'draft': True})
            if item['family'] == 'level' and ('-O1' in item['flags'] or '-O0' in item['flags']):
                # spellings that only the old level tells apart: no better under the own settings, so no search keeps them
                matched, found = judge_record_arrays(search, agent, proj, fn, draft or source, facts, item, profile)
                if matched:
                    return True
                scores.extend(found)
            if item['family'] in ('small_data', 'small_data_fp') and score is not None:
                # the externs the target splits, declared as arrays above the threshold (extern_size_widen)
                from . import small_data_fingerprints
                for child in small_data_fingerprints.widened(item['flags'], source, fn['name'], facts.header, facts.asm):
                    if search.limit - search.tested < RESERVE:
                        break
                    search.check()
                    wide = deep_profiles.probe(search, agent, proj, fn, child, profile, scored=True, review_variants=False)
                    if wide == 0:
                        matched = True
                        return True
                    if wide is not None and wide < score:
                        scores.append({**item, 'family': item['family'] + '_arrays', 'score': wide})
        else:
            if judge_children(search, agent, proj, fn, (draft, source), facts, planned, scores):
                matched = True
                return True
            for item in second_cse_after_fp(net, proj, fn, planned, scores, fn['best_score']):
                if search.limit - search.tested < RESERVE:
                    break
                search.check()
                search.tested += 1  # (its rows)
                score = deep_profiles.probe(search, agent, proj, fn, source, {k: item[k] for k in ('toolchain', 'flags')},
                                            scored=True, review_variants=False)
                if score == 0:
                    matched = True
                    return True
                scores.append({**item, 'score': score})
            if home := stuck_abroad(net.cfg(proj).get('compiler'), facts.own, fn['best_score']):
                record_near = True
                if judge_children(search, agent, proj, fn, (draft, source), facts, [home], scores):
                    matched = True
                    return True
            if near := near_profile(scores, fn['best_score']):
                record_near = True
                if judge_near(search, agent, proj, fn, source, draft, near, facts):
                    matched = True
                    return True
            others = other_compiler_levels(facts, planned, scores, fn['best_score'])
            if others and judge_other_levels(search, agent, proj, fn, source, draft, others, scores):
                matched = True
                return True
            level_keys |= {key(item) for item in others}
            if draft and levels and search.limit - search.tested >= RESERVE:
                draft_own = draft_under_own(search, agent, proj, fn, draft, facts.own)
                if draft_own == 0:
                    matched = True
                    return True
            complete = True
    finally:
        search.phase = previous
        if not matched and (scores or complete):
            lead = refuted_lead(scores) or closer_level(scores, level_keys, fn['best_score'], draft_own)
            record = diagnose(search, agent, proj, fn, source, facts.own, scores, complete, lead=lead,
                              draft_own=draft_own, said=before is not None)
            if record_near:
                record['near'] = True
                if complete:
                    keep(net, proj, fn, source, facts.own, record)
            if not lead and complete and not record.get('adopted'):
                lead = neighbour_lead_unadopted(scores, fn['best_score'], draft_own)
                if lead:
                    record['lead'] = True
                    keep(net, proj, fn, source, facts.own, record)
    if record.get('adopted'):  # (a closer level of the old settings no longer applies: the next pass probes the new ones)
        return bool(record['adopted'].get('matched'))
    if not (climb and complete and lead):
        return False
    from . import ido_compat, profile_climb
    search.phase = 'closer optimisation level'
    try:
        texts = [({'toolchain': e['toolchain'], 'flags': e['flags']},
                  ido_compat.adapted(e['toolchain'], e.get('source') or (draft if e.get('draft') else source)),
                  e['score']) for e in lead]
        spent = search.tested
        matched = profile_climb.explore_level(search, agent, proj, fn, texts)
    finally:
        search.phase = previous
    if not matched and search.tested > spent:  # (no allowance for a single compile: a later pass searches)
        keep(net, proj, fn, source, facts.own, {**record, 'searched': True})
    return matched


def judge_other_levels(search, agent, proj, fn, source, draft, items, scores) -> bool:
    """The text that came closest under the other compiler, and the machine draft, under each of `items`
    (other_compiler_levels), added to `scores`. True when one was exact."""
    from . import deep_profiles
    closest = min((e for e in scores if e['score'] is not None and e['toolchain'] == items[0]['toolchain']),
                  key=lambda e: e['score'])
    texts = [(closest.get('source') or (draft if closest.get('draft') else source),
              {k: closest[k] for k in ('source', 'draft', 'plain', 'kept') if closest.get(k)})]
    if draft and texts[0][0].strip() != draft.strip():
        texts.append((draft, {'draft': True}))
    for item in items:
        for text, which in texts:
            if search.limit - search.tested < RESERVE:
                return False
            search.check()
            score = deep_profiles.probe(search, agent, proj, fn, text, {'toolchain': item['toolchain'], 'flags': item['flags']},
                                        scored=True, review_variants=False)
            if score == 0:
                return True
            if score is not None:
                scores.append({**item, 'score': score, **which})
    return False


def near_profile(scores, own_score) -> dict | None:
    """The closest profile that scores a text at most NEAR_EXACT and clearly under the saved best, or None."""
    if own_score is None:
        return None
    near = [e for e in scores if e['score'] is not None and 0 < e['score'] <= min(NEAR_EXACT, own_score * NOTE_AT)
            and not e.get('children')]
    return min(near, key=lambda e: e['score'], default=None)


def stuck_abroad(default, own, score) -> dict | None:
    """The project's compiler, with its repair children to judge, for a function that sits a few operands from exact
    under another one. The rows left there are that compiler's own habits (a store through `$at`, IDO's `$t6` for a
    leaf's temporaries), which no C changes, while the C that looks far off under the project's compiler was one library
    family from exact (20 under IDO, 650 under SN, 0 after `m2c_field_record_view`)."""
    if not default or default.get('cmd') or not default.get('toolchain') or default['toolchain'] == own.get('toolchain') \
            or not score or score > NEAR_EXACT:
        return None
    return {**probe(default, 'project_default', "the project's compiler"), 'children': NEAR_CHILDREN, 'near': True}


def near_child_order(label: str) -> bool:
    """Frame and declaration families first: a text a few operands short of exact mostly differs in stack slots. The
    family that closed a draft at 1 was 69th of 341 children in the list's own order, 8th of these."""
    return not any(word in label for word in ('frame', 'declar'))


def judge_near(search, agent, proj, fn, source, draft, near, facts) -> bool:
    """The repair families' children of the text a profile came within a few instructions' operands of exact with,
    judged under that profile: a saved draft scored 1 under `-g3 -O2` for a week and one library family made it exact
    there, which only the Deep Permuter's climb would have tried."""
    from . import ido_compat
    text = near.get('source') or (draft if near.get('draft') else source)
    item = {**near, 'children': NEAR_CHILDREN, 'near': True}
    return judge_children(search, agent, proj, fn, (ido_compat.adapted(near['toolchain'], text),), facts, [item])


def cpp_first(child, labels) -> tuple:
    """A C++ profile's children in judging order: the rewrites that make a unit C++ before the rest."""
    label = labels.get(child, '')
    return not label.startswith(('ido_unit_as_ncc', 'cpp_', 'ncc_')), 'argument' not in label


def sibling_child_order(label: str, stages_address: bool, has_calls: bool) -> tuple[int, bool]:
    """Prefer call contracts when available, and staged loads the target actually uses."""
    argument = 'argument' in label
    if has_calls and label in ('forwarded_call_contracts', 'ido_integer_rom_start_argument'):
        return 0, not argument
    if stages_address and label == 'address_temporary':
        return 1, False
    if has_calls:
        return 2, not argument
    return 2, argument or label == 'forwarded_call_contracts'


def judge_children(search, agent, proj, fn, texts, facts, planned, scores=None) -> bool:
    """The repair families' children of each text under each planned profile that asks for them (`children`: how many
    of each), for a source edit and a compiler that only pay off together: judged whatever the text itself scored there,
    since it can be worse under the right compiler than under the wrong one. True when one was exact. Under a C++
    profile each text is also taken as the front end can read it (cpp_adapt), and the closest child is added to
    `scores`, so a clearly closer one is searched from."""
    from . import capture_followup_repairs, cpp_adapt, deep_profiles, draft_repairs, neighbour_levels, repair_asm
    for item in planned:
        profile = {'toolchain': item['toolchain'], 'flags': item['flags']}
        best, cxx = None, cpp_adapt.applies(item['toolchain'])
        sibling = item.get('ido_isa_sibling')
        staged_address = sibling and stages_load_address(facts.words)
        # No load evidence means the sibling retains its usual call-first order.
        has_calls = not staged_address or has_call(facts.words)
        budget = item.get('children', 0)
        if sibling:
            # The edited text can be worse at the configured ISA and exact at its sibling.
            nearby = [fn['best_score'], *(entry['score'] for entry in scores or () if key(entry) == key(item))]
            if any(score is not None and score <= neighbour_levels.CLOSE_SCORE for score in nearby):
                budget = max(budget, IDO_ISA_CHILDREN)
        wanted = [t for t in texts if t and budget]
        if cxx:
            wanted += [cpp_adapt.adapted(item['toolchain'], t) for t in wanted]
        for text in dict.fromkeys(wanted):
            search.check()
            try:
                asm, labels = repair_asm.current(search.net, proj, dict(fn) | {'asm': facts.asm}, text), {}
                callees = capture_followup_repairs.callee_evidence(search.net, proj, fn, text) if sibling else ''
                children = draft_repairs.variants(text, fn['name'], facts.arch, asm, flags=item['flags'],
                                                  header=facts.header, labels=labels, limit=None, callees=callees)
                if cxx:
                    children = sorted(children, key=lambda child: cpp_first(child, labels))
                elif item.get('near'):
                    children = sorted(children, key=lambda child: near_child_order(labels.get(child, '')))
                elif sibling:
                    children = sorted(children, key=lambda child: sibling_child_order(labels.get(child, ''), staged_address, has_calls))
                else:
                    children = sorted(children, key=lambda child: 'argument' not in labels.get(child, ''))
            except Exception:  # noqa: BLE001 - a repair family that fails leaves the text as judged
                logging.getLogger('decompdecomp').info('profile probe: no repairs of %s', fn['name'], exc_info=True)
                continue
            for child in children[:budget]:
                if search.limit - search.tested < RESERVE:
                    return False
                search.check()
                score = deep_profiles.probe(search, agent, proj, fn, child, profile, scored=True, review_variants=False)
                if score == 0:
                    return True
                if cxx and score is not None and (best is None or score < best[0]):
                    best = score, child
        if best and scores is not None:
            scores.append({**item, 'score': best[0], 'source': best[1]})
    return False


def draft_constants(text, name, facts, flags) -> list[tuple[str, str]]:
    """`text` with the float bit patterns m2c passed as integers written as float arguments, its expansions of
    unsigned-to-double conversions written back, and its switch as wide as the target's range check, as one child.
    Each repair alone left a call-heavy dispatcher short of exact: its machine draft scored 2275 under `-O1`, 250 with
    the floats, and 0 with the empty `case` too. A spawner's draft scored 2975, and 2390 with the floats and the
    conversions."""
    from decomprepair import float_bit_argument_repairs, switch_range_repairs, unsigned_double_bias_fold
    child = None
    for _, repaired in float_bit_argument_repairs.variants(text, name, facts.header, facts.arch, flags)[:1]:
        child = repaired
    for _, repaired in unsigned_double_bias_fold.variants(child or text, name, facts.asm)[:1]:
        child = repaired
    for _, repaired in switch_range_repairs.variants(child or text, name, facts.asm)[:1]:
        child = repaired
    return [('draft_constants', child)] if child else []


def judge_record_arrays(search, agent, proj, fn, text, facts, item, profile) -> tuple[bool, list[dict]]:
    """`text` with its byte offsets off one global written as the record array declared there, judged under `profile`:
    (one was exact, the scores). A table initialiser matched only as that array under `-O1`, from its machine draft
    that scored the same under either level.

    Address-named parallel tables indexed by `i * STRIDE` (m2c's usual draft) are tried the same way
    (indexed_symbol_records): a machine draft at 7690 scored 550 as its record array under `-O1`, three steps from
    exact.

    The draft's float constants and switch width (draft_constants) are tried first.

    So is a display list written through a `Gfx **` argument, as the SDK's macros with the parameters' widths
    (gbi_param_shapes): five glyph builders' drafts scored 13000 to 23500 under `-O2` either way, and 0 only as that
    source under `-O1`."""
    from decomprepair import (
        clean_rewrite,
        gbi_param_shapes,
        global_offset_records,
        indexed_symbol_records,
    )

    from . import deep_profiles
    found = []
    flags = profile['flags']
    children = [*draft_constants(text, fn['name'], facts, flags.split() if isinstance(flags, str) else flags),
                *global_offset_records.variants(text, fn['name'], facts.header),
                *indexed_symbol_records.variants(text, fn['name'], facts.header, facts.asm),
                *gbi_param_shapes.variants(text, fn['name'], facts.header),
                *clean_rewrite.variants(text, fn['name'], facts.header)]
    for family, child in children:
        if search.limit - search.tested < RESERVE:
            break
        search.check()
        score = deep_profiles.probe(search, agent, proj, fn, child, profile, scored=True, review_variants=False)
        if score == 0:
            return True, found
        if score is not None:
            label = ('level_constants' if family == 'draft_constants'
                     else 'level_clean' if family.startswith('clean_rewrite')
                     else 'level_records')
            found.append({**item, 'family': label, 'score': score, 'draft': True, 'source': child})
    return False, found


def keep(net, proj, fn, source, own, record) -> None:
    with net.project_store(proj['id']).tx() as db:
        db.execute('INSERT OR REPLACE INTO reuse_trials(function_id,signature,outcome,reason,feedback) VALUES(?,?,?,?,?)',
                   (fn['id'], marker_key(net, fn, source, own, marker_lead(net, proj, fn, own)), 'probed', 'profile probe', json.dumps(record)))


ADOPT_COMPILES = 2  # apply_function_compiler's rejudge of the saved C and the recheck that records it


def adoption(scores, best_score) -> dict | None:
    """The profile to adopt for this function: the one most of its nearest matched neighbours were built with, when the
    saved C itself (not the draft, not a kept attempt) scores strictly better under it than under the function's own
    settings; else another -O level of its compiler (with the instruction set the target shows) under which some text
    scores under half the saved best, when the saved C is strictly better there too. A function of -O1 whose target was
    plainly -O2 kept 30 searches at -O1 (23873) while C of 1840 at -O2 was only noted. None otherwise. Decided from
    scores only: no compile."""
    if best_score is None:
        return None

    def saved(entries):
        mine = [s for s in entries if s.get('score') is not None and not s.get('draft') and not s.get('source')]
        best = min(mine, key=lambda s: s['score'], default=None)
        return best if best is not None and 0 < best['score'] < best_score else None
    if found := saved([s for s in scores if s.get('family') == 'neighbours']):
        return found
    levels = [s for s in scores if s.get('family') == 'level' and s.get('score') is not None]
    far = min((s for s in levels if 0 < s['score'] * 2 < best_score), key=lambda s: s['score'], default=None)
    return far and saved([s for s in levels if key(s) == key(far)])


def adopt_neighbours(search, agent, proj, fn, scores) -> dict | None:
    """Switch this one function to the profile `adoption` picks, the neighbours' or a far closer level.
    An N64 KMC game's matched functions were built `-g` (its nop and delay-slot scheduling), and five hand
    matches in a row began with an agent switching one function to it: the same C went 4945 -> 2425 and 3695 -> 2485,
    and one function had 61 attempts at 4381 that scored 3516 under `-g`. The probe found each and only left a note,
    so the drafts and the Deep Permuter kept scoring under the wrong profile.

    Through `apply_function_compiler`, the same guarded path the compiler comparison's Apply takes: the real judge
    again on the current saved C, strictly better or nothing, refused while an agent holds the function, and only as
    the function's own profile (`function_compilers`), never a compiler range (a function with no ROM position, whose
    profile could only be an address range, is left to the note). The project's automatic-compiler-changes rule
    decides, as for an exact pair. Recorded as a note on the function and in the probe's record; the project page's
    compiler panel lists it with the other function-only profiles, where Apply on the old profile undoes it."""
    from ..network import NetworkError
    net = search.net
    best = adoption(scores, fn['best_score'])
    if best is None:
        return None
    flags = list(best['flags'])
    settings = f"{best['toolchain']} {' '.join(flags)}"
    try:
        current = net._function(fn['name'], proj['slug'])
        fresh = net.project_row(proj['slug'])
        if (current['status'] != 'open' or current['rom_offset'] is None or current['best_score'] != fn['best_score']
                or not net.auto_adjusts(fresh)):
            return None
        if search.limit - search.tested < ADOPT_COMPILES:
            search.log(f'Profile probe: {settings} is closer for {fn["name"]}; no allowance left to apply it.')
            return None
        search.check()
        search.tested += ADOPT_COMPILES
        result = net.apply_function_compiler(proj['slug'], fn['name'], best['toolchain'], flags)
    except NetworkError as error:
        search.log(f'Profile probe left {fn["name"]} on its own settings: {error}')
        return None
    line = (f"Profile probe: {best['why']}, and this saved C scores {best['score']} under {settings} against "
            f"{fn['best_score']} under its own settings, so {fn['name']} now builds with it (this function only; "
            f"score {result.get('score')}). The project page's compiler panel lists it; apply its old profile there "
            "to undo.")
    search.log(f"{fn['name']}: {line}")
    try:
        net.add_note(agent, proj['slug'], line, fn['name'], score_before=fn['best_score'], score_after=result.get('score'))
    except NetworkError as error:
        search.log(f'Profile probe not noted on the function: {error}')
    return {'toolchain': best['toolchain'], 'flags': flags, 'from': fn['best_score'], 'score': result.get('score'),
            'matched': bool(result.get('matched'))}


def diagnose(search, agent, proj, fn, source, own, scores, complete, *, lead=(), draft_own=None, said=False) -> dict:
    """Keep what the probes scored and tell the next agent the best of it, once (`said`: an earlier pass over this C
    already did). Exact pairs were handled by the judge call; this is only the non-exact ones. A pass the allowance cut
    short is not recorded as finished. Returns the record."""
    from ..network import NetworkError
    net = search.net
    scored = [s for s in scores if s['score'] is not None]
    best = min(scored, key=lambda s: s['score'], default=None)
    stored_probes = [{k: v for k, v in s.items() if k != 'source'} for s in scores]
    record = {'own_score': fn['best_score'], 'draft_own_score': draft_own, 'probes': stored_probes, 'complete': complete,
              'lead': bool(lead), 'searched': False, 'other_levels': True, 'second_cse': True,
              'best': best and {**{k: best[k] for k in ('toolchain', 'flags', 'family', 'score')},
                                **{k: True for k in ('draft', 'plain', 'kept') if best.get(k)}}}
    if complete and not any(s['score'] == 0 for s in scores):
        adopted = adopt_neighbours(search, agent, proj, fn, scores)
        if adopted:
            record['adopted'] = adopted
            keep(net, proj, fn, source, own, record)
            return record
    if complete:
        keep(net, proj, fn, source, own, record)
    if said or fn['best_score'] is None:
        return record
    if best is None or best['score'] > fn['best_score'] * NOTE_AT:
        # a level closer for the draft than its own settings are, though not closer than the saved C
        best = next((e for e in lead if e.get('draft')), None)
        if best is None or draft_own is None:
            return record
    settings = f"{best['toolchain']} {' '.join(best['flags'])}"
    which = 'the machine draft (get_function section=draft)' if best.get('draft') else \
        'this saved C with its do-while fences opened and its scaffolding stripped' if best.get('plain') else \
        'the attempt kept under another profile' if best.get('kept') else 'this saved C'
    against = (f"{draft_own} under its own settings (the saved C: {fn['best_score']})"
               if best.get('draft') and draft_own is not None and best['score'] > fn['best_score'] * NOTE_AT else
               f"{'the saved C scores ' if best.get('draft') or best.get('plain') or best.get('kept') else ''}{fn['best_score']} under its own settings")
    line = (f"Profile probe: {which} scores {best['score']} under {settings} ({best['why']}), "
            f"{against}; not exact. Nothing was changed.")
    search.log(f"{fn['name']}: {line}")
    if complete and not any(s['score'] == 0 for s in scores):
        try:
            net.add_note(agent, proj['slug'], line + ' Try its C with that compiler (try_compiler) before more source '
                         'spellings; an exact result there is applied for this function only.', fn['name'],
                         score_before=fn['best_score'], score_after=best['score'])
        except NetworkError as error:
            search.log(f'Profile probe not noted on the function: {error}')
    return record
