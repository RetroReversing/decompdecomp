---
title: Thumb, a call's low half kept in the mask constant's register: the constant is assigned first and the store takes the `&=`
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: observation
date: 2026-12-25
---

What the function looked like and the exact compiler and flags: a 76-instruction GBA menu item drawer that stores a call's
word result as two halves in a record and uses the low half again in a later call, `camelot-gcc -O2 -mthumb
-mthumb-interwork -mcpu=arm7tdmi`. The target has `ldr r4, =0xFFFF; movs r3, #0x96; lsls r3, #1; adds r2, r3; ands r4, r0;
str r4, [r2]`: the half lives in the constant's register, and the member's address is worked out between the constant's
load and the `ands`. The best, `r &= 0xFFFF; p->lo = r;`, keeps it in the result's register.

The source change, and the measured result before and after (the app's judge):
`r = f(..); p->hi = r >> 16; r &= 0xFFFF; p->lo = r;` -> `r = f(..); p->hi = r >> 16; lo = 0xFFFF; p->lo = lo &= r;`, with
`lo` in the later call: 595 -> 0. The member's address in a pointer local taken between `lo = 0xFFFF;` and `lo &= r;`
is exact too.

Failed experiments that would otherwise be repeated:
- `lo = r & 0xFFFF; p->lo = lo;`, or `lo = 0xFFFF; lo &= r; p->lo = lo;`: 880 (the second address after the first store's);
- `p->lo = lo = r & 0xFFFF;`, `p->lo` or `(r & 0xFFFF)` read again: 755 (the address before the constant);
- `r >> 16` in a local of its own with the exact form: 15; the record pointer in a local changes nothing;
- `-O1` with -O2's passes named: the same scores for every spelling;
- the library's families from the best (`prove_chain.py --families all`): 320, then nothing.

What is controlled evidence and what is one function: one function and its copy 0x80000 above, which the same source
matches. decomp-repair rule `thumb_call_halves_low_mask_constant_first` (#5704) makes the exact source from the best.
