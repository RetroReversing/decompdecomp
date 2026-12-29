"""What a MIPS target's own instructions say about the compiler profile it was built with (app/profile_probe.py).

Words only: no diff, no compile. The rules that read them are the profile probe's and the console's.
"""
from __future__ import annotations

import struct

JR_RA = 0x03E00008
NOP = 0
MOVE_FP_SP = (0x03A0F021, 0x03A0F025, 0x03A0F02D)  # `$fp = $sp` written as addu, or, daddu


def words_of(code: bytes, big_endian: bool = True) -> list[int]:
    count = len(code) // 4
    if not count:
        return []
    return list(struct.unpack(('>' if big_endian else '<') + f'{count}I', code[:count * 4]))


def float_pool_through_at(words) -> bool:
    """A float read through the assembler's own temporary: `lui $at, %hi(X)` and then `lwc1 $fN, %lo(X)($at)`. SN GCC
    splits a global in the compiler above its `-G` threshold and leaves a smaller one to the assembler, which uses `$at`:
    the target's float pool words (small data) are the second kind."""
    for before, word in zip(words, words[1:]):
        if before >> 26 == 0x0F and (before >> 16) & 31 == 1 and word >> 26 == 0x31 and (word >> 21) & 31 == 1:
            return True
    return False


GPR_LOADS = (0x20, 0x21, 0x23, 0x24, 0x25, 0x27, 0x37)  # lb lh lw lbu lhu lwu ld
ACCESSES = (*GPR_LOADS, 0x28, 0x29, 0x2B, 0x3F, 0x31, 0x35, 0x39, 0x3D)  # and sb sh sw sd lwc1 ldc1 swc1 sdc1


def stages_load_address(words) -> bool:
    """A displacement added into a separate register, then loaded through at offset zero."""
    for add, load in zip(words, words[1:]):
        source, base = (add >> 21) & 31, (add >> 16) & 31
        if (add >> 26 == 0x09 and add & 0xFFFF
                and source not in (0, 1, base, 29, 30) and base not in (0, 1, 29, 30)
                and load >> 26 in GPR_LOADS and (load >> 21) & 31 == base and not load & 0xFFFF):
            return True
    return False


def has_call(words) -> bool:
    """Whether the listing contains a MIPS direct, register-indirect, or branch-and-link call."""
    return any(word >> 26 == 3
               or (word >> 26 == 0 and word & 63 == 9 and (word >> 11) & 31)
               or (word >> 26 == 1 and (word >> 16) & 31 in (16, 17, 18, 19))
               for word in words)


def _addresses_built(words):
    """[(index of the `addiu`, register, (hi, lo))] of each `lui r; addiu r, r, lo` pair, the two at most three apart."""
    out = []
    for index, word in enumerate(words):
        if word >> 26 != 0x0F:
            continue
        register = (word >> 16) & 31
        for at in range(index + 1, min(index + 4, len(words))):
            add = words[at]
            if add >> 26 == 0x09 and (add >> 21) & 31 == register == (add >> 16) & 31:
                out.append((at, register, (word & 0xFFFF, add & 0xFFFF)))
                break
    return out


def reloads_call_argument_address(words) -> bool:
    """An address built in `$a0`-`$a3` for a call and built again after it. KMC GCC 2.7.2 at `-O2` keeps such a symbol in a
    saved register across the call (`-fexpensive-optimizations` copies it to a pseudo CSE then reuses), so a target that
    reloads it was built without them: a 113-instruction function was 2325 with them and exact from C without."""
    built = _addresses_built(words)
    for index, word in enumerate(words):
        if word >> 26 != 3:
            continue
        passed = {address for at, register, address in built if 4 <= register <= 7 and index - 6 <= at <= index + 1}
        if any(at > index + 1 and address in passed for at, _, address in built):
            return True
    return False


def word_load_through_at(words) -> bool:
    """An integer load from a symbol plus a register written by the assembler with `$at`, though the loaded register was
    free for it: `lui $at, %hi(X); addu $at, $at, $rB; lbu $rT, %lo(X)($at)` with `$rT` neither `$at` nor `$rB`. GNU as
    (KMC GCC 2.7.2's and gcc-2.8.1-pm's) builds that address in the destination (`lui $rT; addu $rT, $rT, $rB`) and
    uses `$at` only when the destination is the base; SN's assembler (asn64: the SN packs and gcc-2.8.1-pm-sn-as)
    always uses `$at`. A 45-instruction function of a KMC game scored 15 on its KMC profile with only those three rows,
    and its saved C was exact under sn-n64-272-0001-as0004; that game has this form in some 370 functions and the GNU
    form in 3."""
    for index in range(len(words) - 2):
        lui, add, load = words[index:index + 3]
        if lui >> 26 != 0x0F or (lui >> 16) & 31 != 1 or add >> 26 != 0 or add & 63 not in (0x21, 0x2D):
            continue
        rs, rt = (add >> 21) & 31, (add >> 16) & 31
        if (add >> 11) & 31 != 1 or 1 not in (rs, rt):
            continue
        base = rt if rs == 1 else rs
        target = (load >> 16) & 31
        if load >> 26 in GPR_LOADS and (load >> 21) & 31 == 1 and target not in (0, 1, base):
            return True
    return False


def table_access_through_at(words) -> bool:
    """An access to a symbol plus a register whose address was built in `$at`, whatever the register loaded: the compiler
    left `lw $rT, X($rB)` to the assembler. A compiler that splits addresses writes both halves itself, in registers of
    its own (GCC never allocates `$at`), so on such a pack it is a sign of `-mno-split-addresses`. A sign only: a table
    at a literal address is left to the assembler either way."""
    return any(lui >> 16 == 0x3C01 and add >> 26 == 0 and add & 63 in (0x21, 0x2D) and (add >> 11) & 31 == 1
               and 1 in ((add >> 21) & 31, (add >> 16) & 31) and access >> 26 in ACCESSES and (access >> 21) & 31 == 1
               for lui, add, access in zip(words, words[1:], words[2:]))


def keeps_symbol_address(words) -> bool:
    """A symbol's whole address built in a register of its own and first used with offset 0 (`lui $v1; addiu $v1, $v1, X;
    sh $v0, 0($v1)`): `-fforce-addr` does that to every global. Weak alone, since a pointer to a record's first member or
    an array's first element looks the same (417 of 35,993 matched SN GCC 2.8.1 functions built without the option)."""
    for i, (lui, add) in enumerate(zip(words, words[1:])):
        reg = (add >> 16) & 31
        if lui >> 26 != 0x0F or add >> 26 != 0x09 or (add >> 21) & 31 != (lui >> 16) & 31 or reg in (0, 1):
            continue
        for word in words[i + 2:i + 14]:
            op = word >> 26
            if op in ACCESSES and (word >> 21) & 31 == reg:
                if word & 0xFFFF == 0:
                    return True
                break
            if op in (4, 5, 0x14, 0x15) or op in ACCESSES[len(GPR_LOADS):]:
                continue  # a branch or a store writes no register
            if ((word >> 11) & 31 if op == 0 else (word >> 16) & 31) == reg:
                break
    return False


def multiplies_floats(words) -> bool:
    """It multiplies single floats (`mul.s`), as `-ffast-math` makes a division by a constant."""
    return any(word >> 21 == 0x230 and word & 63 == 2 for word in words)


def moves_with_daddu(words) -> bool:
    """The register copies (`move`) written as 64-bit `daddu rd, rs, $zero`, never as `addu`/`or`: the assembler that
    built it expands `move` to daddu. KMC GCC 2.7.2's GNU as 2.6 expands it to addu under `-mgp32`, so no flag of that
    pack writes it: on two KMC games 9,047 open functions had this form and none had ever matched (68,153 matched
    functions of KMC games all write addu). gcc-2.8.1-pm (GCC 2.8.1 and its GNU as) with the function's own flags wrote
    it: 585 of 2,615 open functions of one of them were exact with their saved C and no source edit."""
    daddu = other = False
    for word in words:
        if word >> 26 != 0 or (word >> 16) & 31 != 0 or not (word >> 11) & 31:
            continue  # only SPECIAL `rd = rs op $zero` with a real destination
        funct = word & 63
        if funct == 0x2D:
            daddu = True
        elif funct in (0x21, 0x25):
            other = True
    return daddu and not other


def uses_ldc1(words) -> bool:
    return any(word >> 26 == 0x35 for word in words)


def ends_jr_ra_nop(words) -> bool:
    """The code ends `jr $ra; nop` with something before it a scheduler could have put in the slot: SN GCC 2.8.1 fills
    that slot whenever it can, SN 2.7.2's builds do not."""
    if len(words) < 4 or list(words[-2:]) != [JR_RA, NOP]:
        return False
    before = words[-3]
    op, funct = before >> 26, before & 63
    transfer = op in (1, 2, 3, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17) or (op == 0 and funct in (8, 9, 0xC, 0xD))
    return before != NOP and not transfer


def frame_release_before_nop(words) -> bool:
    """The code ends `addiu $sp, $sp, N; jr $ra; nop`: the frame is released and the return's slot left empty, though
    nothing stopped the release from going there. KMC GCC 2.7.2 at -O2 puts it in the slot: of 89,638 functions matched
    with it in N64 games, 554 end this way."""
    return len(words) >= 4 and list(words[-2:]) == [JR_RA, NOP] and words[-3] >> 16 == 0x27BD \
        and 0 < words[-3] & 0xFFFF < 0x8000


def keeps_frame_pointer(words) -> bool:
    """The prologue copies `$sp` into `$fp`: GCC's unoptimised (`-O0`) code does it in every function, optimised code
    omits the frame pointer unless it needs one (`alloca`)."""
    return any(word in MOVE_FP_SP for word in words[:16])


def saves_before_parameter_moves(words) -> bool:
    """The prologue stores every saved register first and only then copies the parameters into them (`sw $s1; sw $s0;
    move $s3, $a3`), as code GCC never ran its second scheduler over does (-O1, -O0 or -fno-schedule-insns2). The
    scheduler pairs each store with its copy (`sw $s3; move $s3, $a3; sw $s2; ...`). Needs three stores and two copies
    in the first basic block: fewer say nothing. Of one KMC game's matched functions with that many, all 87 built -O2
    interleaved them and all 13 built -O1 did not."""
    saves, moves = [], []
    for index, word in enumerate(words):
        op, rs, rt, rd, func = word >> 26, (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31, word & 63
        if op == 0x2B and rs == 29 and (16 <= rt <= 23 or rt in (30, 31)):  # sw $s*/$fp/$ra, n($sp)
            saves.append(index)
        elif op == 0 and func in (0x21, 0x25) and rt == 0 and 4 <= rs <= 7 and (16 <= rd <= 23 or rd == 30):
            moves.append(index)
        elif op in (1, 2, 3, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17) or (op == 0 and func in (8, 9)):
            break
    return len(saves) >= 3 and len(moves) >= 2 and min(moves) > max(saves)


def reads_through_held_address(words) -> bool:
    """A symbol's address built into a register (`lui r; addiu r, r`) and two or more other offsets read or written
    through it before the next jump: GCC folds `sym + 4` into the instruction itself for a pointer that holds a
    constant address, and keeps `4(r)` under `-fforce-addr`."""
    for index, word in enumerate(words):
        if word >> 26 != 0x0F:  # lui
            continue
        register = (word >> 16) & 31
        built = next((at for at in range(index + 1, min(index + 3, len(words)))
                      if words[at] >> 26 == 9 and (words[at] >> 21) & 31 == register == (words[at] >> 16) & 31), None)
        if register in (1, 29) or built is None:
            continue
        offsets = set()
        for after in words[built + 1:]:
            op, base, rt = after >> 26, (after >> 21) & 31, (after >> 16) & 31
            if op in (1, 2, 3, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17) or (op == 0 and after & 63 in (8, 9)):
                break
            load, store = op in (0x20, 0x21, 0x23, 0x24, 0x25), op in (0x28, 0x29, 0x2B)
            if base == register and (load or store or op in (0x31, 0x35, 0x39, 0x3D)) and after & 0xFFFF:
                offsets.add(after & 0xFFFF)
            written = (after >> 11) & 31 if op == 0 and after else rt if load or 8 <= op <= 15 else None
            if written == register:
                break
        if len(offsets) >= 2:
            return True
    return False


def _general_writes(word) -> set[int]:
    """The general registers an instruction writes (a call: every one the callee may change)."""
    op, rs, rt, rd = word >> 26, (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31
    if op == 0:
        return set() if word & 63 == 8 or 0x18 <= word & 63 <= 0x1F else {rd}
    if op == 3:
        return {*range(1, 16), 24, 25, 31}
    if op in (0x10, 0x11, 0x12):
        return {rt} if rs in (0, 1, 2) else set()
    return {rt} if 8 <= op <= 15 or op in (0x18, 0x19, 0x1A, 0x1B, 0x37) or 0x20 <= op <= 0x27 else set()


def _symbol_highs(words):
    """(index, register) of each `lui` that builds the high half of an address in the console's cached RAM (0x80000000 to
    0x807FFFFF), but the assembler's own `$at` ones. A constant with that high half is a pointer too."""
    for index, word in enumerate(words):
        register = (word >> 16) & 31
        if word >> 26 == 0x0F and 0x8000 <= word & 0xFFFF < 0x8080 and register != 1:
            yield index, register


def splits_symbol_addresses(words) -> bool:
    """A symbol's address whose two halves the compiler wrote itself (GCC's -msplit-addresses): its `lui` finished in
    another register (`lui $v1, %hi(X); addiu $s0, $v1, %lo(X)`), or read or written through a register that is
    neither the assembler's `$at` nor the one being loaded (`lui $v1, %hi(X); lw $a0, %lo(X)($v1)`, `lui $v0;
    sw $a0, %lo(X)($v0)`). A compiler that leaves the address to the assembler writes `la`, `lw` and `sw` with the
    symbol, which only ever build it in the one register or in `$at`.

    Counted over the functions of the N64 games of one collection: 5 of 113,057 matched with KMC GCC 2.7.2 have it, none
    of 10,749 matched with GCC 2.8.1's own port or SN 2.7.2's 0001 build, 3 in 10 of those matched with SN GCC 2.8.1,
    and 39,523 of the 161,887 then open on a KMC profile."""
    for index, register in _symbol_highs(words):
        for after in words[index + 1:index + 13]:
            op, base, value = after >> 26, (after >> 21) & 31, (after >> 16) & 31
            if base == register:
                if op == 9 and value != register:
                    return True
                if (op in ACCESSES and after & 0xFFFF and words[index] & 0xFFFF != 0x8000  # (0x80000000: a constant)
                        and not (op in GPR_LOADS and value == register)):
                    return True
            if register in _general_writes(after) or register in _general_reads(after) or _transfers(after):
                break
    return False


def _dead(words, index, register) -> bool:
    """`register` is written again, or the function returns, before anything from `index` on reads it (in a straight line)."""
    for at in range(index, len(words)):
        if words[at] == JR_RA:
            return at + 1 == len(words) or register not in _general_reads(words[at + 1])
        call = words[at] >> 26 == 3 or (words[at] >> 26 == 0 and words[at] & 63 == 9)
        if register in _general_reads(words[at]) or (call and 4 <= register <= 7):  # (a call may read its arguments)
            return False
        if register in _general_writes(words[at]):
            return True
    return True


def builds_table_address(words) -> bool:
    """One access to a table whose address was built in a register of its own though nothing else reads it: `lui $v1;
    addiu $v1, $v1, %lo(T); addu $v0, $v0, $v1; sw $a0, 0($v0)`. A compiler that leaves addresses to the assembler folds
    the symbol into the access (`sw $a0, T($v0)`), whatever the C says, unless the address is used again. 55 of 106,842
    functions matched with KMC GCC 2.7.2 at -O2 have it, 1,336 of 34,262 matched with SN GCC 2.8.1, and 10,329 of the
    161,468 then open on a KMC profile."""
    for index, table in _symbol_highs(words):
        built = next((at for at in range(index + 1, min(index + 6, len(words)))
                      if words[at] >> 26 == 9 and (words[at] >> 21) & 31 == table == (words[at] >> 16) & 31), None)
        if built is None or any(table in _general_writes(w) for w in words[index + 1:built]):
            continue
        added = next((at for at in range(built + 1, min(built + 5, len(words))) if table in _general_reads(words[at])), None)
        if added is None or words[added] >> 26 or words[added] & 0x7FF != 0x21:  # addu
            continue
        operands, address = {(words[added] >> 21) & 31, (words[added] >> 16) & 31}, (words[added] >> 11) & 31
        if 0 in operands or len(operands) < 2:
            continue
        for at in range(added + 1, min(added + 4, len(words))):
            op, base, value = words[at] >> 26, (words[at] >> 21) & 31, (words[at] >> 16) & 31
            load = op in (*GPR_LOADS, 0x31, 0x35)
            if (load or op in (0x28, 0x29, 0x2B, 0x39, 0x3D)) and base == address and not words[at] & 0xFFFF:
                again = op in GPR_LOADS and value == address  # (the address is read over: a jump table's `jr` is another shape)
                if op in (0x28, 0x29, 0x2B) and value in (address, table) or again and any(
                        w >> 26 == 0 and w & 63 == 8 and (w >> 21) & 31 == address for w in words[at + 1:at + 4]):
                    break
                if (again or _dead(words, at + 1, address)) and (table == address or _dead(words, added + 1, table)):
                    return True
                break
            if address in _general_reads(words[at]) | _general_writes(words[at]):
                break
    return False


DIVISIONS = (0x1A, 0x1B, 0x1E, 0x1F)  # SPECIAL functs: div, divu, ddiv, ddivu
TRAPS = (0x0D, 0x34)  # SPECIAL functs: break, teq (the checks an assembler or a later GCC puts after a division)


def divides_without_traps(words) -> bool:
    """A division with no divide-by-zero check after it (`div $0,rs,rt; mflo rd` where an assembler's macro writes
    `bnez rt; nop; break 7` and, when signed, the `break 6` overflow check). GNU as and SN's asn64 both expand C's
    divisions with the checks, so code without them was built with them turned off: an N64 game built with SN GCC 2.8.1
    has 124 bare divisions in its own code while its library's keep both."""
    for index, word in enumerate(words):
        if word >> 26 or word & 63 not in DIVISIONS or (word >> 6) & 0x3FF:  # (rd and shamt are 0 in a division)
            continue
        if not any(after >> 26 == 0 and after & 63 in TRAPS for after in words[index + 1:index + 4]):
            return True
    return False


INTEGER_LOADS = (0x20, 0x21, 0x23, 0x24, 0x25)  # lb lh lw lbu lhu
LWC1 = 0x31


def _general_reads(word) -> set[int]:
    """The general registers an instruction reads (the ones a load before it could have written)."""
    op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
    if op == 0:
        return {rs, rt} if word & 63 > 3 else {rt}  # (sll, srl and sra take their amount from the word)
    if op in (0x02, 0x03, 0x0F):  # j, jal, lui
        return set()
    if op in (0x10, 0x11, 0x12):  # a coprocessor instruction reads one only to move it there
        return {rt} if rs in (4, 5, 6) else set()
    return {rs, rt} if op in (0x04, 0x05, 0x14, 0x15) or 0x28 <= op <= 0x2E else {rs}


def _float_reads(word) -> set[int]:
    """The float registers an instruction reads, both halves of a double."""
    op, form, ft, fs = word >> 26, (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31
    if op == 0x39:  # swc1
        return {ft}
    if op != 0x11 or form < 16:
        return {fs} if op == 0x11 and form == 0 else set()  # mfc1
    read = {fs, ft} if word & 63 < 4 or word & 63 >= 0x30 else {fs}  # the arithmetic and the comparisons take two
    return read | {r | 1 for r in read} if form == 17 else read


def _transfers(word) -> bool:
    op = word >> 26
    return op in (1, 2, 3, 4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17) or (op == 0 and word & 63 in (8, 9)) \
        or (op == 0x11 and (word >> 21) & 31 == 8)


def has_doubleword(words) -> bool:
    """Whether any instruction works on 64-bit integer registers, which only MIPS III has."""
    for word in words:
        op, form, funct = word >> 26, (word >> 21) & 31, word & 63
        if op in (0x18, 0x19, 0x1A, 0x1B, 0x27, 0x2C, 0x2D, 0x37, 0x3F) or (op == 0x11 and form in (1, 5)) \
                or (op == 0 and funct in (0x14, 0x16, 0x17, 0x1C, 0x1D, 0x1E, 0x1F, 0x2C, 0x2D, 0x2E, 0x2F,
                                          0x38, 0x3A, 0x3B, 0x3C, 0x3E, 0x3F)):
            return True
    return False


def mips_isa(words) -> str | None:
    """'-mips1' or '-mips2', the instruction set IDO built the code for, or None when nothing in it says.

    A MIPS I processor doesn't wait for a load, so its assembler puts a `nop` between a load and an instruction that uses the
    value when it finds nothing else to put there (after a result's load before the epilogue too). For MIPS II it never does.
    MIPS II code uses the value at once, and has branch-likely, `ldc1`/`sdc1` and `trunc.w`. Of the 17,148 matched
    IDO functions of 19 N64 projects, all 682 with the first tell were built `-mips1` and all 6,300 with the second `-mips2`. A `nop` after `mtc1`/`mfc1` says nothing: both have it. Code with both kinds says nothing."""
    one = two = False
    for index, word in enumerate(words):
        op, form = word >> 26, (word >> 21) & 31
        if op in (0x14, 0x15, 0x16, 0x17, 0x35, 0x3D) or (op == 0x11 and form == 8 and word >> 17 & 1) \
                or (op == 0x11 and form in (16, 17) and word & 63 == 0x0D):
            two = True
        target = (word >> 16) & 31
        if not (op == LWC1 or (op in INTEGER_LOADS and target)) or index + 1 == len(words) \
                or (index and _transfers(words[index - 1])):  # (in a delay slot what runs next is not what stands next)
            continue
        after = words[index + 1]
        if after == NOP:
            one = True
        elif target in (_float_reads if op == LWC1 else _general_reads)(after):
            two = True
    return None if one == two else '-mips1' if one else '-mips2'
