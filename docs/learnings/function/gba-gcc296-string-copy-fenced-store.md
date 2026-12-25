---
title: GCC 2.96, a string copy that reads the byte twice and stores it inside a one-shot loop (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 16-instruction Thumb string copy. The byte is loaded, copied and the copy compared (`ldrb r2, [r1]; adds r3, r2, #0; cmp r3, #0`),
and in the loop the `strb` comes before the source pointer's `adds r1, #1`. `-freorder-blocks` changes nothing here.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0 for the
function and its copy):

| C | score |
| --- | --- |
| m2c's draft: the byte in a `u8` local, `if` round a `do { } while` | 285 |
| the byte in a `u8` local and a copy of it in an `s32` | 80, the two registers exchanged |
| `while (*s != 0) { *d++ = *s++; }` | 60, only the `strb` one row too late |
| `while (*s != 0) { do { *d = *s; } while (0); s++; d++; }` | 0 |

The rule: the copied register is the second read of `*s`, which cse replaces by the first, so write both reads and no local. The
fence keeps the store above the pointer's step. It is a lever, probably not the original's C: which release and pass order gave the
row without it was not checked (gba-gcc-296-near-misses-are-gcc-30.md is the likely reason).

Failed experiments that would otherwise be repeated:

- The fence round either pointer step instead of the store, an index loop, `for`, `goto`, locals for either pointer, a `volatile` or `s8`
  store: none better than 60.
- `-fno-schedule-insns`, `-fno-strict-aliasing` and `-fno-regmove` change neither the 60 nor the 0.
- `prove_chain.py --families all` from the 60 had no improving child of 21: `*d++ = *s++;` leaves no store statement to fence.

What is controlled evidence and what is one function: each row is one edit on one function. decomp-repair's rule
`thumb_string_copy_fenced_store` (#5717) reaches 0 from the first and the third row in one step.
