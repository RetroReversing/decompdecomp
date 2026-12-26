"""Which IDO release built a MIPS function, read from habits only one of them has.

IDO 5.3 and 7.1 compile the same C differently, so C that is right for one looks far from right under the other, and no
search walks towards it: an N64 game built mostly with 7.1 had whole files built with 5.3, their functions searched under
7.1 for days (a byte counter narrowed in a plain `for` loop was 0 under 5.3 and 4,250 under 7.1, while the closest text
tuned for 7.1 was 2,300 under both, so comparing scores never found it). Each habit below was controlled (the same C
under both compilers) and then counted over every function of the user's IDO games, by the profile it matched with:
12,313 matched 5.3 functions showed them in hundreds of places; 50,731 matched 7.1 functions and 71 `ido-7.1-ncc` ones
never did.

IDO 5.3's signs (`ugen` computes into a fresh temporary and moves the result back, its front end copies records
through `$at`):

- a record copy through `$at`: `lw $at, a(rX)` with a `sw $at, b(rY)` within four instructions;
- a byte or halfword value narrowed into a temporary: `andi $tN, $sM, 0xff` with `move $sM, $tN` after it;
- an `s16`/`s8` local shifted into a temporary: `sll $tN, $sM, 16; sra $sM, $tN, 16`;
- an `s16` result converted through a temporary: `sra $tN, $v0, 16; move $v0, $tN`;
- an argument shifted into a temporary: `sll $tN, $aM, 2; addiu $aM, $tN, K`;
- an argument register narrowed through a temporary: `andi $tN, $aM, 0xffff; move $aM, $tN` within three instructions
  (`f((u16)(g() + 3))`, or a `u8` parameter). 7.1 writes `andi $aM, $aM, 0xffff`. Counted apart: 788 of 13,056
  functions matched with 5.3 have it and none of 52,843 matched with 7.1, and 1,542 open functions set to 7.1 had it
  and no other sign. Four of a fighting game's, 375 to 1,410 under 7.1, had been filed as an unknown source form.

IDO 7.1's sign, used only when the target shows none of those: a saved register narrowed or sign-extended in place
(`andi $sN, $sN, 0xff`, `sll $sN, $sN, 16; sra $sN, $sN, 16`).

The absence of a sign says nothing. A sign only chooses which profile is tried, and named in the brief; the judge's
linked verdict decides a match, and the usual recheck any change of a function's settings.

`cxx_sign` is apart: a target that looks like C++ compiled by NCC (a virtual call through a cfront-style
`{s16 delta; function}` table, a switch's cases tested in source order, or a float multiply by a literal, which NCC
keeps in the order written and `cfe` does not) is worth `ido-7.1-ncc` too. Two more need what the judge compiled or
the C says (`draft_cxx_why`): an argument plus a constant kept in the argument register where C takes a saved one, and
a product by a loaded 2.0f that the C writes `2.0f *` (`cfe` folds it to an add).

`tabled_cxx`: a virtual call beside a jump table of four entries (`sltiu $at, r, 4`). IDO's own front ends table a switch
from five cases, so the C++ one there was MIPSpro 7.2.1's, over IDO 5.3's or 7.1's back end. An N64 flight game's update
method had 79 attempts under `ido-7.1`, where no spelling makes that table: 10,518 there, 5,696 at its first C++ compile
under MIPSpro, then exact. The one other open function with both signs, of all the MIPS games of one collection, went
from 350 to 165 with its saved C as it stood (3,335 under `ido-7.1-ncc`). Of two matched ones, one is MIPSpro's and one
`ido-6.0-tables4`'s (jump_table_profiles), so it is a probe and never a verdict.
"""
from __future__ import annotations

import re
import struct

OLD = 'ido-5.3'
NEW = 'ido-7.1'
NCC = 'ido-7.1-ncc'
OLD_NCC = 'ido-5.3-ncc'
TABLING_NCC = ('mipspro-7.2.1-ido5.3-ncc', 'mipspro-7.2.1-ncc')  # NCC front ends that table a switch of four cases

SAVED = range(16, 24)
ARGUMENTS = range(4, 8)
RESULTS = (2, 3)
RECORD_COPY = 'record copy through $at'
NARROWED_TEMPORARY = 'a narrow value narrowed through a temporary'
ARGUMENT_TEMPORARY = 'an argument shifted through a temporary'
ARGUMENT_NARROWED = 'an argument narrowed through a temporary'


def _words(code: bytes, big_endian: bool) -> list[int]:
    return list(struct.unpack((">" if big_endian else "<") + f"{len(code) // 4}I", code[:len(code) // 4 * 4]))


def _fields(w: int) -> tuple[int, int, int, int, int, int]:
    return w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, w & 63


def _move(w: int, to: int, source: int) -> bool:
    """`move to, source` (`or` or `addu` with $zero)."""
    return w in (source << 21 | to << 11 | 0x25, source << 21 | to << 11 | 0x21)


def old_signs(words: list[int]) -> list[str]:
    """The IDO 5.3 habits a target shows (the module's docstring), in a fixed order; [] when it shows none."""
    found = set()
    for k, w in enumerate(words):
        op, rs, rt, rd, sa, fn = _fields(w)
        after = words[k + 1] if k + 1 < len(words) else 0
        nop, nrs, nrt, nrd, nsa, nfn = _fields(after)
        if op == 0x23 and rt == 1 and rs != 1:  # lw $at
            if any(x >> 26 == 0x2B and (x >> 16) & 31 == 1 and (x >> 21) & 31 != 1 for x in words[k + 1:k + 5]):
                found.add(RECORD_COPY)
        if op == 0xC and w & 0xFFFF in (0xFF, 0xFFFF) and rs != rt and rs not in ARGUMENTS:  # andi rt, rs
            if any(_move(x, rs, rt) for x in words[k + 1:k + 9]):
                found.add(NARROWED_TEMPORARY)
        if op == 0xC and w & 0xFFFF in (0xFF, 0xFFFF) and rs != rt and rs in ARGUMENTS:  # the same of an argument
            if any(_move(x, rs, rt) for x in words[k + 1:k + 4]):
                found.add(ARGUMENT_NARROWED)
        if op != 0 or fn != 0:  # sll rd, rt, sa
            continue
        if sa in (16, 24) and nop == 0 and nfn == 3 and nsa == sa and nrt == rd:  # sra nrd, rd, sa
            if nrd == rt and rd != rt and rt in SAVED:
                found.add(NARROWED_TEMPORARY)
            elif rd in RESULTS and nrd != rd and any(_move(x, rd, nrd) for x in words[k + 2:k + 4]):
                found.add(NARROWED_TEMPORARY)
        if 1 <= sa <= 4 and rt in ARGUMENTS and rd != rt and rd not in ARGUMENTS:  # sll $t, $a, k; addiu $a, $t, c
            added = after
            if nop == 3 or (nop == 0 and nfn == 9):  # jal/jalr: the add sits in its delay slot
                added = words[k + 2] if k + 2 < len(words) else 0
            aop, ars, art = _fields(added)[:3]
            if aop == 9 and ars == rd and art == rt:
                found.add(ARGUMENT_TEMPORARY)
    return [sign for sign in (RECORD_COPY, NARROWED_TEMPORARY, ARGUMENT_TEMPORARY, ARGUMENT_NARROWED) if sign in found]


def new_sign(words: list[int]) -> bool:
    """A saved register narrowed or sign-extended in place, which only IDO 7.1 was measured to do."""
    for k, w in enumerate(words):
        op, rs, rt, rd, sa, fn = _fields(w)
        if op == 0xC and w & 0xFFFF in (0xFF, 0xFFFF) and rs == rt and rs in SAVED:
            return True
        if op == 0 and fn == 0 and sa in (16, 24) and rd == rt and rt in SAVED and k + 1 < len(words):
            nop, _, nrt, nrd, nsa, nfn = _fields(words[k + 1])
            if nop == 0 and nfn == 3 and nsa == sa and nrt == rd and nrd == rd:
                return True
    return False


def release(code: bytes, big_endian: bool = True) -> str | None:
    """'ido-5.3' or 'ido-7.1' when the target shows that release's habits, else None."""
    words = _words(bytes(code or b''), big_endian)
    if old_signs(words):
        return OLD
    return NEW if new_sign(words) else None


def why(code: bytes, big_endian: bool = True) -> str:
    words = _words(bytes(code or b''), big_endian)
    signs = old_signs(words)
    if signs:
        return f"it shows {' and '.join(signs)}, which IDO 7.1 never writes"
    return 'it narrows a saved register in place, which IDO 5.3 was not measured to do' if new_sign(words) else ''


def other_release(own, code: bytes, big_endian: bool = True) -> dict | None:
    """`own`'s flags under the IDO release the target shows, when that is not `own`'s: {toolchain, flags}, else None.
    A C++ (NCC) function moves to the other release's back end only on the record copy, the one sign measured there."""
    toolchain = (own or {}).get('toolchain')
    if toolchain not in (OLD, NEW, NCC, OLD_NCC) or (own or {}).get('cmd'):
        return None
    words = _words(bytes(code or b''), big_endian)
    signs = old_signs(words)
    if toolchain == NEW and signs:
        other = OLD
    elif toolchain == NCC and RECORD_COPY in signs:
        other = OLD_NCC
    elif toolchain == OLD and not signs and new_sign(words):
        other = NEW
    else:
        return None
    flags = own['flags']
    return {'toolchain': other, 'flags': flags.split() if isinstance(flags, str) else list(flags)}


def virtual_call(words: list[int]) -> bool:
    """`lh $r, K($v); lw $t9, K+4($v)` ... `jalr $t9`: a call through a cfront-style `{s16 delta; function}` slot.
    (The delta is added to the object for `$a0` after it, so it is loaded into a temporary as often as into an
    argument register.)"""
    for k, w in enumerate(words):
        op, rs = w >> 26, (w >> 21) & 31
        if op != 0x21:  # lh
            continue
        offset = w & 0xFFFF
        for j in range(k + 1, min(k + 4, len(words))):
            u = words[j]
            if u >> 26 == 0x23 and (u >> 21) & 31 == rs and (u & 0xFFFF) == offset + 4:
                target = (u >> 16) & 31
                if any(x >> 26 == 0 and x & 63 == 9 and (x >> 21) & 31 == target for x in words[j + 1:j + 6]):
                    return True
    return False


def four_case_table(words: list[int]) -> bool:
    """A jump through a table of four entries: `sltiu $at, r, 4` and, a few instructions later, a `jr` through a register
    other than `$ra` (jump_table_profiles.four_case_table, on the target's words)."""
    for k, w in enumerate(words):
        if w >> 26 == 0xB and (w >> 16) & 31 == 1 and w & 0xFFFF == 4:
            if any(x >> 26 == 0 and x & 63 == 8 and (x >> 21) & 31 != 31 for x in words[k + 1:k + 9]):
                return True
    return False


def tabled_cxx(own, code: bytes, big_endian: bool = True) -> list[dict]:
    """`own`'s flags under each of TABLING_NCC, for an IDO function that calls through a vtable and tables four cases."""
    toolchain = (own or {}).get('toolchain') or ''
    if own is None or own.get('cmd') or not toolchain.startswith('ido-'):
        return []
    words = _words(bytes(code or b''), big_endian)
    if not (four_case_table(words) and virtual_call(words)):
        return []
    flags = own['flags']
    return [{'toolchain': tid, 'flags': flags.split() if isinstance(flags, str) else list(flags)} for tid in TABLING_NCC]


def source_order_switch(words: list[int]) -> bool:
    """Three or more `beq $r, $at` tests of one register, closed by `b`, their constants not ascending: `edgcpfe` tests
    a switch's cases in the order written, while `cfe` sorts them and makes a compare tree of many. Four of four such
    functions of one game were NCC's; a sorted chain, or two tests, proves nothing."""
    register, tested, constant, gap = None, [], None, 0
    for w in words:
        op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        if op in (9, 0xD) and rs == 0 and rt == 1:  # li $at, K (often in the previous test's delay slot)
            value = w & 0xFFFF
            constant = value - 0x10000 if op == 9 and value & 0x8000 else value
        elif op in (4, 0x14) and 1 in (rs, rt) and rs != rt and constant is not None:  # beq $r, $at
            tested_register = rs if rt == 1 else rt
            if tested_register != register:
                register, tested = tested_register, []
            tested.append(constant)
            constant, gap = None, 0
            continue
        elif op == 4 and rs == 0 and rt == 0:  # b
            if len(tested) >= 3 and tested != sorted(tested):
                return True
            register, tested, gap = None, [], 0
            continue
        gap += 1
        if gap > 4:
            register, tested = None, []
    return False


def argument_sum_kept(words: list[int], rows) -> bool:
    """The target adds a constant to an argument register in place and stores it on the stack, and the compiled C
    (`rows`: the judge's diff) put that sum in a saved register."""
    for k, w in enumerate(words):
        op, rs, rt = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        if op != 9 or rs != rt or rs not in ARGUMENTS:  # addiu $aN, $aN, K
            continue
        if not any(x >> 26 == 0x2B and (x >> 21) & 31 == 29 and (x >> 16) & 31 == rs for x in words[k + 1:k + 8]):
            continue
        value = w & 0xFFFF
        ours = re.compile(rf'addiu\s+\$?s[0-7],\s*\$?a{rs - 4},\s*(?:0x{value:x}|{value})\b', re.I)
        if any(len(row) == 3 and ours.search(row[2]) for row in rows or ()):
            return True
    return False


def loaded_two(words: list[int]) -> bool:
    """`lui $at, 0x4000; mtc1 $at, $f` and a later `mul.s` with that register."""
    at_two, held = False, set()
    for w in words:
        op, rs, rt, rd, _, fn = _fields(w)
        if op == 0xF and rt == 1:
            at_two = w & 0xFFFF == 0x4000
        elif op == 0x11 and rs == 4 and rt == 1 and at_two:  # mtc1 $at, $fN
            held.add(rd)
        elif op == 0x11 and rs == 16 and fn == 2 and held & {rt, rd}:  # mul.s
            return True
    return False


def draft_cxx_why(own, code: bytes, rows, source: str, big_endian: bool = True) -> str:
    """Why the function's C (`source`, compiled to `rows`) says it was C++, or ''. Only for a plain IDO 7.1 one."""
    if (own or {}).get('toolchain') != NEW or own.get('cmd'):
        return ''
    words = _words(bytes(code or b''), big_endian)
    if argument_sum_kept(words, rows):
        return 'it keeps an argument plus a constant in place and spills it, where the C takes a saved register'
    if loaded_two(words) and re.search(r'(?<![\w.])2\.0f \*|\* 2\.0f\b', source or ''):
        return 'it multiplies by a loaded 2.0f, which IDO\'s C front end folds to an add'
    return ''


def literal_multiply(words: list[int]) -> bool:
    """`mul.s` with a register a float literal was just built in (`lui $at, K; mtc1 $at, $fN`)."""
    literals = {}
    for k, w in enumerate(words):
        if w >> 26 == 0x11 and (w >> 21) & 31 == 4 and (w >> 16) & 31 == 1:  # mtc1 $at, $fN
            literals[(w >> 11) & 31] = k
        if w >> 26 == 0x11 and (w >> 21) & 31 == 16 and w & 63 == 2:  # mul.s
            used = {(w >> 11) & 31, (w >> 16) & 31}
            if any(k - at <= 12 for register, at in literals.items() if register in used):
                return True
    return False


def cxx_profile(own, code: bytes, ncc_in_project: bool, big_endian: bool = True) -> dict | None:
    """`own`'s flags under `ido-7.1-ncc`, for a plain IDO 7.1 function that looks like NCC's C++: a virtual call, or (in
    a game that already has NCC matches) a float multiply by a literal. None otherwise."""
    if (own or {}).get('toolchain') != NEW or own.get('cmd'):
        return None
    words = _words(bytes(code or b''), big_endian)
    if not (virtual_call(words) or source_order_switch(words) or (ncc_in_project and literal_multiply(words))):
        return None
    flags = own['flags']
    return {'toolchain': NCC, 'flags': flags.split() if isinstance(flags, str) else list(flags)}


TABLED_WHY = ('it calls through a C++ class table and has a jump table of four entries, which IDO\'s own front ends make from '
              'five cases only')


def project_uses(cfg: dict, toolchain: str) -> bool:
    """Whether anything of the project builds with `toolchain`."""
    used = [cfg.get('compiler') or {}, *(cfg.get('compiler_ranges') or []), *(cfg.get('function_compilers') or {}).values()]
    return any(p.get('toolchain') == toolchain for p in used)


def candidates(cfg: dict, own, code: bytes, big_endian: bool = True) -> list[tuple[dict, str]]:
    """[(profile, why)] the target's own code points to, best first; [] when it points nowhere."""
    out = [(profile, TABLED_WHY) for profile in tabled_cxx(own, code, big_endian)]
    if other := other_release(own, code, big_endian):
        out.append((other, why(code, big_endian)))
    ncc = project_uses(cfg, NCC) or project_uses(cfg, OLD_NCC)
    if cxx := cxx_profile(own, code, ncc, big_endian):
        out.append((cxx, 'it looks like C++ built by NCC (a virtual call, a switch tested in source order, or a float multiply by '
                         'a literal in a game with NCC matches)'))
        if ncc and (old := other_release(cxx, code, big_endian)):
            out.append((old, 'it looks like C++ and copies a record through $at, as IDO 5.3\'s back end under NCC does'))
    elif other and other['toolchain'] == OLD and ncc and RECORD_COPY in old_signs(_words(bytes(code or b''), big_endian)):
        out.append(({'toolchain': OLD_NCC, 'flags': other['flags']},
                    'it copies a record through $at, and the game has C++ built by NCC'))
    return out
