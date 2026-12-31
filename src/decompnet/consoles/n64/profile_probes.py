"""The N64's per-function compiler profiles, judged automatically under an open function's saved C (app/profile_probe.py).

Games of the console mix compilers inside one build: SN GCC 2.8.1's project default holds for most of the code, and the
rest was built by an older SN compiler or by the library's own. About two-thirds of ~1,000 hand matches of one SN 2.8.1
game needed a profile of its own, and each had a tell in the target:

- an epilogue `jr $ra; nop` after an instruction a scheduler could have moved into the slot: SN GCC 2.8.1 always fills
  it, SN 2.7.2 (the 0001, 0004 and 0006 builds; 0001 with 0004's assembler where doubles load with `ldc1`) does not.
  Its flags are the game's `-G0 -mips3 -O2 -mgas -meb -mhard-float` (no `-mcpu`) or `-G8 -mips2 -O2`;
- an `ldc1` anywhere in the target: the pack `sn-n64-272-0001-as0004` (0001's compiler, 0004's assembler), whatever the
  function's own profile and epilogue; it leads the plan (`lead`), three flag sets, one trial each;
- an integer load from a symbol plus a register whose address the assembler built in `$at` with the destination free,
  on a function whose own pack assembles with GNU as (KMC GCC 2.7.2, gcc-2.8.1-pm): an SN assembler wrote it, so
  `sn-n64-272-0001-as0004` and `gcc-2.8.1-pm-sn-as` with the function's own flags (a KMC game: 15 -> 0, no source edit);
- register copies written as `daddu rd, rs, $zero` (no `addu`/`or` move), on a function whose own pack is KMC GCC
  2.7.2: its GNU as 2.6 writes addu under `-mgp32`, gcc-2.8.1-pm's assembler writes daddu, so `gcc-2.8.1-pm` with the
  function's own flags (two KMC games had 9,047 such open functions and no match among them; 585 of one game's 2,615
  open functions were exact that way with their saved C), and then with `-msplit-addresses` added: without it that
  compiler leaves a `lw` or `la` of a symbol whole, so nothing of it fills the delay slot of a `jal` (in one game 252
  open functions scored 1 under KMC, the moves alone, and 160 under the plain flags; most of them were exact with it);
- a symbol's address whose halves the compiler wrote itself (`splits_symbol_addresses`), on a function whose own pack
  always leaves addresses to the assembler (KMC GCC 2.7.2, gcc-2.8.1-pm, SN 2.7.2's 0001 build): SN GCC 2.8.1, then
  SN 2.7.2's 0006 build. Hardly any C under the function's own pack can be exact (5 of 113,057 matched ones), so these
  are `refuted` probes: the search goes on under them even where the saved C, tuned to the wrong compiler, scores no
  better (of 50 such near-misses of KMC games, 36 were closer as they stood under one of the two);
- a table indexed through `$at` on an SN GCC 2.8.1 function (`table_access_through_at`): 2.8.1 splits addresses itself
  by default, so the same flags with `-mno-split-addresses` (of the matched functions built with that option 7 of 203
  show it, of the 36,000 built without it 23; an audio library's switch went 510 -> 0 with no source edit), and with
  `-fforce-addr` beside it: one game's libultra and libaudio were built with both (six routines exact so, in the SDK's
  own C; two of them, which divide by a constant, with `-ffast-math` too). A symbol's address
  kept in a register (`keeps_symbol_address`) is a weaker sign: it leads the plan for known library code only;
- one access to a table whose address sits in a register of its own (`builds_table_address`), on a KMC function at
  -O2: SN GCC 2.8.1, then SN 2.7.2's 0004 build with `-G8 -mips2` (37 of 40 such near-misses were closer under an SN
  compiler, against 19 of 40 KMC near-misses without it; one queue function went 200 -> 0 with one array rewrite
  under the second, while KMC folds the symbol whatever the C says);
- an epilogue `addiu $sp, $sp, N; jr $ra; nop` on a function whose own pack is KMC GCC 2.7.2 at -O2 (or -O2 -g, which
  only imitates it by leaving the slot empty): KMC fills the slot, SN 2.7.2 does not, so its builds, 0006 first, with
  the function's own flags less `-g` (one KMC-default game: 41 saved sources exact under 0006 unchanged, after 323
  functions had been matched under KMC `-g`; that leaves the register saves' order to a one-shot fence);
- library code (libultra's `osXxx`, rmon and scheduler blocks): KMC GCC 2.7.2 with `-G0 -mips3 -O2 -mgp32 -mfp32`,
  the SDK's own compiler (46 of 49 library functions of that game matched with it);
- library code of a game built with IDO (`library`): the SDK's libultra was built its own way, not the game's. One
  IDO 7.1 `-O2 -mips2` game had about 28 controller pak, EEPROM and motor routines exact from the stock reference C
  that needed only a per-function profile: `-O2 -mips1` (IDO 5.3 or 7.1; a `nop` after loads and no branch-likely) or
  IDO 5.3 `-O1 -mips2` (locals kept on the stack);
- a division with no `break 7` check after it, on a function whose own pack is an original SN one: its own compiler and
  flags with the SN driver's `-mno-check-zero-division` (sn64.py), as the game code of one SN 2.8.1 game was built.

The floating-point and small-data variants of one compiler, and the profile most matched neighbours use, are rules of the
processor and the project (app/profile_probe.py). This only names the console's compilers; the judge decides.
"""
from __future__ import annotations

import re

from ...arch import mips_profile_evidence as rules
from .sn64 import NO_DIVIDE_CHECKS

SN_281 = 'sn-n64-281'
KMC = 'gcc-2.7.2-kmc'
SN_272 = ('sn-n64-272-0001', 'sn-n64-272-0004', 'sn-n64-272-0006')
SN_272_FLAGS = (['-G8', '-mips2', '-O2'], ['-G0', '-mips3', '-O2', '-mgas', '-meb', '-mhard-float'])
SN_281_FLAGS = ['-G0', '-mips3', '-O2', '-mgas', '-meb', '-mcpu=VR4300', '-mhard-float', '-mfp64']
KMC_LIBRARY_FLAGS = ['-G0', '-mips3', '-O2', '-mgp32', '-mfp32']
NO_SPLIT = '-mno-split-addresses'
SPLIT = '-msplit-addresses'
SPLIT_FAMILY = 'gcc281_split_addresses'
FORCE_ADDR = '-fforce-addr'
AS0004 = 'sn-n64-272-0001-as0004'  # 0001's compiler, 0004's assembler: the one that writes `ldc1`
# the pack's flag sets, in the order to judge them: the game's own, then the two older SN 2.7.2 ones
SN_AS_281 = 'gcc-2.8.1-pm-sn-as'
PM_281 = 'gcc-2.8.1-pm'  # GCC 2.8.1 with its own GNU as, which writes `move` as daddu
# the packs that assemble with GNU as, and the SN-assembler packs to try for each, nearest compiler first
GNU_AS = {KMC: (AS0004, SN_AS_281), 'gcc-2.8.1-pm': (SN_AS_281, AS0004)}
# the packs whose compiler never writes a symbol address's halves itself (no -msplit-addresses)
ASSEMBLER_ADDRESSES = (KMC, PM_281, SN_AS_281, SN_272[0], AS0004)
# the packs the SN driver runs cc1n64 and asn64 for (sn64.py's compile_source), where `-mno-check-zero-division` works
SN_ORIGINAL = (SN_281, *SN_272, AS0004)
IDO_LIBRARY_FLAGS = ['-G', '0', '-non_shared', '-Xcpluscomm']
IDO_MIPS1_FLAGS = ['-O2', '-mips1', *IDO_LIBRARY_FLAGS, '-Wab,-r4300_mul', '-woff', '649,838,712']
IDO_O1_FLAGS = ['-O1', '-mips2', *IDO_LIBRARY_FLAGS]
AS0004_FLAGS = (['-G0', '-mips3', '-O2', '-mgas', '-meb', '-mhard-float'], ['-G8', '-mips2', '-O2'], ['-G0', '-mips2', '-O2'])


def _branch_likely(word) -> bool:
    """A MIPS II branch-likely (`beql`, `bltzl`, `bc1fl`...), which `-mips1` never writes."""
    op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
    return 0x14 <= op <= 0x17 or (op == 1 and rt in (2, 3, 18, 19)) or (op == 0x11 and rs == 8 and bool(rt & 2))


def _locals_on_stack(words) -> bool:
    """Two or more `lw` of a temporary register from the frame: what `-O1` does with locals. Only orders the trials."""
    temporaries = {*range(8, 16), 24, 25}
    return sum(w >> 26 == 0x23 and (w >> 21) & 31 == 29 and (w >> 16) & 31 in temporaries for w in words) >= 2


def library(own_toolchain, words) -> list[dict]:
    """The profiles libultra was built with, for a library function of an IDO game, the likeliest first."""
    if not str(own_toolchain).startswith('ido-'):
        return []
    mips1 = [] if any(map(_branch_likely, words)) else [('ido-5.3', IDO_MIPS1_FLAGS), ('ido-7.1', IDO_MIPS1_FLAGS)]
    o1 = [('ido-5.3', IDO_O1_FLAGS)]
    return [{'toolchain': toolchain, 'flags': list(flags), 'family': 'libultra_ido',
             'why': "it is library code, and libultra's IDO builds used their own flags"}
            for toolchain, flags in (o1 + mips1 if _locals_on_stack(words) else mips1 + o1)]


def _at_level(flags, own_flags) -> list[str]:
    """`flags` at the -O level the function's own flags name."""
    level = next((f for f in reversed(list(own_flags)) if f.startswith('-O')), None)
    return [level if level and f.startswith('-O') else f for f in flags]


def compiler_addresses(facts) -> list[dict]:
    """The SN packs whose compiler builds symbol addresses itself, for a target that shows it on a function whose own
    pack never does (the module's docstring). Two profiles at most."""
    from ...app import fp_fingerprints
    own, flags = facts.own['toolchain'], list(facts.own.get('flags') or ())
    if own not in ASSEMBLER_ADDRESSES:
        return []
    if rules.splits_symbol_addresses(facts.words):
        other = (SN_272[2], [f for f in flags if f != '-g'])
        family, why = 'split_addresses', "the compiler wrote its symbol addresses' halves itself, which " \
            f'{own} always leaves to the assembler'
    elif own == KMC and '-O2' in flags and rules.builds_table_address(facts.words):
        other = (SN_272[1], list(SN_272_FLAGS[0]))
        family, why = 'table_address', 'it builds a table\'s address in a register for a single access, where ' \
            "KMC GCC 2.7.2 folds the symbol into the access"
    else:
        return []
    first = _at_level(SN_281_FLAGS, flags)
    code = b''.join(w.to_bytes(4, 'big' if facts.big_endian else 'little') for w in facts.words)
    if fp_fingerprints.why(first, code, (), facts.big_endian):
        first = fp_fingerprints.flipped(first)
    return [{'toolchain': toolchain, 'flags': chosen, 'family': family, 'lead': True, 'refuted': True, 'why': why}
            for toolchain, chosen in ((SN_281, first), other)]


def probes(facts) -> list[dict]:
    own = facts.own['toolchain']
    out = library(own, facts.words) if facts.sdk else []
    out += compiler_addresses(facts) + unsplit_addresses(facts) + forced_addresses(facts)
    if rules.uses_ldc1(facts.words):
        # A double loaded with `ldc1` (2.7.2's 0001 assembler splits it into two `lwc1`): the 0004 assembler writes it,
        # and 0001's compiler is the one games used with it. This holds on any profile and with any epilogue: a delay slot
        # the compiler filled, or a function already on a 2.7.2 profile, says nothing against the pack. (Other consoles
        # have no assembler-split pair of compilers in their registries, so there is no analogue for them to add.)
        # The lane runs it once per (function, saved C, profile): deep_profiles.probe's cache, and `plan` only offers
        # an installed pack (facts.ready), so nothing is fetched for it.
        for flags in AS0004_FLAGS:
            out.append({'toolchain': AS0004, 'flags': list(flags), 'family': 'sn272_ldc1', 'lead': True,
                        'why': 'its target loads a double with `ldc1`, which only the 0004 assembler writes (0001 writes two `lwc1`)'})
    if own in GNU_AS and rules.word_load_through_at(facts.words):
        # A symbol-plus-register load whose address is built in `$at` with the destination free: SN's assembler wrote
        # it, and the function's own pack assembles with GNU as, which cannot, whatever its flags (`lead`). The
        # function's own flags (SN's cc1 judged a KMC function the same with and without `-mgp32 -mfp32`), the SN pack
        # of the same compiler generation first.
        for toolchain in GNU_AS[own]:
            out.append({'toolchain': toolchain, 'flags': list(facts.own.get('flags') or ()), 'family': 'sn_assembler',
                        'lead': True, 'why': 'its target loads from a symbol plus a register through `$at` with the '
                                             'destination free, which only an SN assembler writes'})
    if own == KMC and rules.moves_with_daddu(facts.words):
        out.append({'toolchain': PM_281, 'flags': list(facts.own.get('flags') or ()), 'family': 'gcc281_assembler',
                    'lead': True, 'why': 'its target copies registers with `daddu rd, rs, $zero`, which KMC GCC 2.7.2\'s '
                                         'assembler never writes (it writes addu) and gcc-2.8.1-pm\'s does'})
    if own in (KMC, PM_281) and rules.moves_with_daddu(facts.words) and SPLIT not in (facts.own.get('flags') or ()):
        out.append({'toolchain': PM_281, 'flags': [*(facts.own.get('flags') or ()), SPLIT], 'family': SPLIT_FAMILY,
                    'lead': True, 'why': 'its target copies registers with `daddu`, which gcc-2.8.1-pm\'s assembler writes, '
                                         'and with split addresses one half of a load can fill a delay slot as GCC 2.7.2 does'})
    flags = list(facts.own.get('flags') or ())
    if own == KMC and '-O2' in flags and rules.frame_release_before_nop(facts.words):
        for toolchain in reversed(SN_272):
            out.append({'toolchain': toolchain, 'flags': [f for f in flags if f != '-g'], 'family': 'sn272', 'lead': True,
                        'why': 'it releases its frame before `jr ra; nop`, a slot KMC GCC 2.7.2 fills and SN GCC 2.7.2 '
                               'leaves empty'})
    if own == SN_281 and rules.ends_jr_ra_nop(facts.words):
        order = list(SN_272)
        for toolchain in order:
            for flags in SN_272_FLAGS:
                out.append({'toolchain': toolchain, 'flags': list(flags), 'family': 'sn272',
                            'why': 'its epilogue is `jr ra; nop`, which SN GCC 2.8.1 never leaves (it fills the slot)'})
    if own != KMC and facts.sdk and not own.startswith('ido-'):
        out.append({'toolchain': KMC, 'flags': list(KMC_LIBRARY_FLAGS), 'family': 'kmc_library',
                    'why': "it is library code, and libultra was built with KMC GCC 2.7.2"})
    if own in SN_ORIGINAL and rules.divides_without_traps(facts.words):
        # An SN pack writes the target's bare divisions only through the driver option, so the other SN packs this
        # plan tries get it too, and the function's own pack with it leads.
        out = [*untrapped(facts), *(dict(p, flags=[*p['flags'], NO_DIVIDE_CHECKS])
                                    if p['toolchain'] in SN_ORIGINAL and NO_DIVIDE_CHECKS not in p['flags'] else p
                                    for p in out)]
    return out


def _split_where_the_target_did_not(rows) -> bool:
    """A row whose target builds an address's high half in `$at` (the assembler did) and whose candidate builds the same
    one in a register of its own (the compiler did): a plain `lwc1` of a global, which no table access shows."""
    for row in rows or ():
        theirs, ours = (re.match(r'\s*lui\s+\$(\w+),\s*(\S+)', str(text or '')) for text in tuple(row)[1:3])
        if theirs and ours and theirs[1] == 'at' != ours[1] and theirs[2] == ours[2]:
            return True
    return False


def unsplit_addresses(facts) -> list[dict]:
    """SN GCC 2.8.1 with `-mno-split-addresses` for a target that indexes a table through `$at`, or loads a global
    through it where the judged candidate splits the address, and with the other floating-point file too when the
    target's registers point to it (one game's audio library mixes them)."""
    from ...app import fp_fingerprints
    own, flags = facts.own['toolchain'], list(facts.own.get('flags') or ())
    table = rules.table_access_through_at(facts.words)
    if own != SN_281 or NO_SPLIT in flags or not (table or _split_where_the_target_did_not(facts.rows)):
        return []
    why = ('it indexes a table through `$at`' if table else 'it loads a global through `$at` where the candidate splits it') \
          + ', an address the compiler left to the assembler, and SN GCC 2.8.1 splits addresses itself unless told not to'
    out = [{'toolchain': own, 'flags': [*flags, NO_SPLIT], 'family': 'no_split_addresses', 'lead': True, 'why': why}]
    code = b''.join(w.to_bytes(4, 'big' if facts.big_endian else 'little') for w in facts.words)
    if any(f in fp_fingerprints.FP_FLAGS for f in flags) and fp_fingerprints.why(flags, code, facts.rows, facts.big_endian):
        out.append({'toolchain': own, 'flags': [*fp_fingerprints.flipped(flags), NO_SPLIT], 'family': 'no_split_addresses_fp',
                    'lead': True, 'why': why + ', and its float registers the other file'})
    return out


def forced_addresses(facts) -> list[dict]:
    """SN GCC 2.8.1 with `-mno-split-addresses` and `-fforce-addr` together, and with `-ffast-math` where the target
    multiplies floats. Not `refuted`: the saved C was tuned under other flags and may well score worse
    (3182 for the right C where the tuned best had 420)."""
    own, flags = facts.own['toolchain'], list(facts.own.get('flags') or ())
    if own != SN_281 or FORCE_ADDR in flags:
        return []
    table, kept = rules.table_access_through_at(facts.words), rules.keeps_symbol_address(facts.words)
    if not table and not kept:
        return []
    lead = table or facts.sdk
    why = "its symbol addresses look like an SDK library's built with -mno-split-addresses and -fforce-addr"
    pair = [*flags, *(f for f in (NO_SPLIT, FORCE_ADDR) if f not in flags)]
    out = [{'toolchain': own, 'flags': pair, 'family': 'force_addresses', 'lead': lead, 'why': why}]
    if '-ffast-math' not in flags and rules.multiplies_floats(facts.words):
        out.append({'toolchain': own, 'flags': [*pair, '-ffast-math'], 'family': 'force_addresses_fast_math', 'lead': lead,
                    'why': why + ', and it multiplies where the C may divide by a constant'})
    return out


def untrapped(facts) -> list[dict]:
    """The function's own SN pack and flags with `-mno-check-zero-division`, and with the other floating-point flag
    too when the target's registers point to it (two-thirds of one SN 2.8.1 game's hand matches needed `-mfp32`, and
    its divisions are all bare: either flag alone leaves the other's rows). A `lead`: no other flag makes asn64 leave a
    division without its checks."""
    from ...app import fp_fingerprints
    own, flags = facts.own['toolchain'], list(facts.own.get('flags') or ())
    if NO_DIVIDE_CHECKS in flags:
        return []
    why = 'its target divides with no divide-by-zero check (`break 7`), which asn64 adds unless the driver writes it bare'
    out = [{'toolchain': own, 'flags': [*flags, NO_DIVIDE_CHECKS], 'family': 'no_divide_checks', 'lead': True, 'why': why}]
    if own in SN_272:
        # The other SN 2.7.2 builds with the same flags, the newest first: one SN 2.7.2 game's bare-dividing sprite
        # drawer was saved under 0004 and exact only under 0006 with the option, and the builds' neighbour and project
        # probes never carry it, so without this no plan reaches that pair.
        out += [{'toolchain': other, 'flags': [*flags, NO_DIVIDE_CHECKS], 'family': 'no_divide_checks_sn272', 'lead': True,
                 'why': why + ', and another SN GCC 2.7.2 build may be the one it was built with'}
                for other in reversed(SN_272) if other != own]
    code = b''.join(w.to_bytes(4, 'big' if facts.big_endian else 'little') for w in facts.words)
    if any(f in fp_fingerprints.FP_FLAGS for f in flags) and fp_fingerprints.why(flags, code, facts.rows, facts.big_endian):
        out.append({'toolchain': own, 'flags': [*fp_fingerprints.flipped(flags), NO_DIVIDE_CHECKS],
                    'family': 'no_divide_checks_fp', 'lead': True, 'why': why + ', and its float registers the other file'})
    return out
