---
title: A scaled sprite drawer from its matched sibling, its tile masks a halfword power-of-two exponent helper
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 1085-instruction N64 function that draws a sprite's pieces scaled to a rectangle, one `gDPLoadTextureBlock` a format
arm. The saved best (m2c's draft) stood at 62777. A sibling of the same file (79% alike, 1144 instructions) was matched:
its source with this function's packets and arms, its small functions as `static inline`, was 20725 at the first compile.
Only the tile masks still differed. The target has, twelve times:

    beq $v0, 1, L2; addu $v1, $v0, $zero; addiu $v0, $a0, 1
    L: addu $a0, $v0, $zero; srav $v0, $v1, $v0; bne $v0, $a2, L; addiu $v0, $a0, 1
    L2: sllv $v1, 1, $a0; ..; slt $v1, $v1, $v0; bnel $v1, $zero, ..; addiu $a0, $a0, 1

That is one inline helper called inside the macro's mask arguments, with a halfword counter and result:

    static inline s16 log2s(s16 v) {
        s16 i = 0;
        while ((v >> i) != 1) { i++; }
        if ((1 << i) < v) { i++; }
        return i;
    }

By type of result and counter: `s16`/`s16` 0, `u8`/`s16` 0, `s32`/`s16` 2850, `u8`/`u8` and `u16`/`u16` 3780, `s32`/`u8` and
`s32`/`u16` 6435, `s32`/`s32` 20725 (the counter is then stepped in place, `bnel`, and the last step is `slt; addu`). A
halfword counter's step goes through a temporary, and a shift count needs no extension of it, so no `sll`/`sra` shows
the width.

Where the calls stand matters as much. Staged in locals before the packet they are 15855; in the packet's fields 0.

Controlled: decomp-repair rules `m2c_ceil_log2_loop_inline_helper` (the finished source with the loops written as m2c writes
them 38880 -> 0; m2c's draft 62777 -> 52562) and `ceil_log2_helper_halfword_counter` (20725 -> 0), #7418. The sibling's source
under this function's name scores 57174, better than the saved best: judge a matched look-alike first.
