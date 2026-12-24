---
title: an inline handle resolve needs its result seeded with zero and a dead bit 16 test
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 48-instruction GBA (Thumb) state step: it resolves a global 16-bit handle (`ldr` the slot and the base, `cmp r1, #0`,
`ldrh r1, [r1]`, `adds r1, r1, r0`, `adds r0, r1, #0`), passes three coordinates read as `lsls #8` / `lsrs #0x10` to a
spawn call, stores the result and sets two callbacks. Target saves only `r4`. old_agbcc -mthumb-interwork -O2.

The source change, and the measured result before and after (scores, the judge used):

The app's judge gave the machine draft 1930 (saved) and accepted the final source as exact (0). Local `fast_judge` steps:

1. A `static inline` resolver returning into one `Obj *` local: 965 to 1030, with `r5` also saved.
2. The three coordinates named as `u16` locals before the call (the `+ 0x50` stays in the argument): 550.
3. Inside the resolver `do { base = *anchor; } while (0);`, and at the caller `u16 *t = 0; t = resolve(&slot, &anchor);
   p = (Obj *)t;`: 10.
4. In the resolver, after `entry = (u16 *)(u32)*entry;` the test `if ((u32)entry & 0x10000) entry = 0;`, which can
   never fire on a 16-bit value and compiles to no instruction: 0.

Failed experiments that would otherwise be repeated:

Step 4 without the seeded second local stayed at 540. Without it, several hundred spellings of the resolver (parameter
lists, load order, `do { } while (0)` depths, statement order) and `prove_chain --families all` stayed at 540.

What is controlled evidence and what is one function:

One function. Which compiler pass the seeded local and the dead test change was not isolated.
