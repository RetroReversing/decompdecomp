---
title: A literal table base puts a later loop bound in another register under GCC 2.96 (Thumb)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 51-instruction search over 0x2FF records of
0x20 bytes, starting at a scaled index plus a fixed address below work RAM (`ldr r2, =0x01FF8030; lsls r3, r3, #0xd; adds
r4, r3, r2`). The found arm sits behind the epilogue and ends in `b`, so `-freorder-blocks` was needed: the same C is 1060
without it and 0 with it.

The source change, and the measured result before and after (scores, the judge used), in the isolated judge at the flags
above:

- the saved best, `p = (u8 *)((v * 3) * 0x2000 + 0x01FF8030)` and `*(s32 *)p == arg0`: 15. The bound `0x2FE`, loaded in
  the loop, is in `r2` where the target has `ldr r3, =0x2FE; cmp r5, r3`, and `cmp r3, r7` is the wrong way round;
- the address from a symbol (`extern u8 D_01FF8030[];`): 5;
- and the compare as `arg0 == *(s32 *)p`: 0. The match uses the typed form, `extern Rec D_01FF8030[][0x300]; p =
  D_01FF8030[save->slot];`.

The app recorded the function and its copy in the ROM's second half as matched under that per-function profile. The rules
are decomp-repair's `thumb_scaled_index_literal_base_symbol` and `thumb_loaded_member_compare_second`.

Failed experiments that would otherwise be repeated:

- With the literal and the compare already turned round (10), these leave the bound in `r2`: `<= 0x2FE`, guard clauses with
  `continue`, declaration order, `p++, i++`, a do-while, a `break` at the head, the literal as a two-dimensional array cast or as an
  unfolded sum.
- Worse: an unsigned counter (210), subscripts for the walked pointer (580), `0xFFFF` in a local (705 as `s32`, 1585 as
  `u16`), the bound in a local (1765), a `goto` loop (1750).
- `-fno-gcse`, `-fno-regmove`, `-fno-rerun-cse-after-loop`, `-fno-rerun-loop-opt`, `-fno-expensive-optimizations` and
  `-fno-optimize-register-move`, each added alone, change nothing.

What is controlled evidence and what is one function: only the literal against the symbol changed between 10 and 0, on one
function (its copy is the same code). Why is a hypothesis: reload loads an integer constant and takes its registers in
turn, so one constant fewer there moves the next one. No compiler dump was read.
