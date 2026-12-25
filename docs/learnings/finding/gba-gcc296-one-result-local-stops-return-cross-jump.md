---
title: Two returns of the same constant, each copied from its own register, need one result variable and one exit (GCC 3.0 and 2.96, Thumb)
kind: finding
compiler: camelot-gcc -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -foptimize-sibling-calls -fcse-follow-jumps -fcse-skip-blocks -fgcse -fexpensive-optimizations -fstrength-reduce -frerun-cse-after-loop -frerun-loop-opt -fcaller-saves -fforce-mem -fschedule-insns -fschedule-insns2 -fregmove
evidence: verified
date: 2026-12-25
---

What the function looked like and the exact compiler and flags: a Thumb save-file writer of about 300 instructions with nine exits.
The first exit is in line, `adds r0, r6, #0` and the epilogue; a later one is `bne L; b far` with `adds r0, r4, #0; b epilogue` at the
end of the function. Both registers hold -1. Written with `return index;` and `return -1;`, both compilers make one block of the
two: `movs r0, #1; rsbs r0, r0, #0` at the first exit, and the later test is a `beq` back to it.

The rule, as the output and the dumps read: each `return` sets `r0` and is followed by a use of `r0`, so two exits have enough in
common for cross-jumping, and both sets carry a `REG_EQUAL -1` note, which lets it replace the two registers by the constant. With
one result local (`result = index; goto out;` ... `out: return result;`) the use stands once, at the shared exit, and each arm
keeps its own copy. The notes are in the dumps (`-da`, `.combine`); that the use is what tips it was not checked in the compiler's source.

The source change, and the measured result before and after (the isolated judge, each row the exact source with one thing undone;
the app recorded 0 for the exact one):

| source | GCC 2.96, the flags above | GCC 3.0 -O2 |
| --- | --- | --- |
| exact | 0 | 0 |
| nine plain `return`s | 5200 | 5200 |
| the buffer's address by name at each use, not one local `u8 *base = D_...;` | 6390 | 6900 |
| the copies called directly, not through a forwarding `static inline` | 200 | 0 |

- All the exits in the block have to go through the result: changing only one of the two that merge left the score where it was
  (5130) or made it worse (7765, 7950). The first three exits were enough; the rest made no difference.
- The inline is gba-gcc296-pool-literals-through-an-inline.md: `0x1EF0` as the third argument was loaded before `adds r0, r5, #0`.
- The flags are gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md without `-fstrict-aliasing`: with it the exact source is 60, a
  `mov r6, r8` before `str r0, [r5, #0x20]`.

Failed experiments that would otherwise be repeated: which of the two exits returns the constant, the local holding -1 or the
index; `else` in place of the early exit; the range test as two tests; `goto` over the failing arm. All kept the merged block. At
`-O2 -freorder-blocks` the exact source is 14296 and the one with plain returns 9702, so the score there points the wrong way: get
the C exact under GCC 3.0 first.

What is controlled evidence and what is one function: the table is controlled, on one function (its copy at another address has
the same code).
