---
title: GCC 3.0 copies a parameter out of its argument register when the parameter is assigned again, and the block's constants take its place
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 41-instruction Thumb function that swaps two bits
of a byte array. It starts `adds r4, r1, #0; adds r5, r2, #0`, builds the constants 1 and 7 in `r1` and `r2`, and later has each
bit's mask in the register that held the bit's number: `lsls r4, r3`, `lsls r5, r2`. Our C had every instruction but the two copies.

The rule: a parameter read only in the first block is a local quantity, and local-alloc prefers the argument register it came
in. Assigned again, as in `a = 1 << (a & 7);`, the same pseudo dies twice and lives on into other blocks. local-alloc then leaves
it to global.c (`REG_N_DEATHS` must be 1), which runs after the block's constants have taken `r1` and `r2`. A parameter copied at
entry whose saved register later holds a value made from it says that the source assigned the parameter.

The source change, and the measured result before and after (the isolated judge; the app recorded 0):

| C | score |
| --- | --- |
| both pointers, then `ma = 1 << (a & 7); mb = 1 << (b & 7);` | 1090 |
| the same with the masks in `a` and `b` | 0 |
| the masks in `a` and `b`, each right after its pointer | 665 |

How the bits are tested and stored did not matter: `!= 0`, `? 1 : 0` and `if (v) v = 1` all give the same code.

Failed experiments that would otherwise be repeated: 144 pairs of `static inline` get-bit and set-bit helpers, best 1975.

What is controlled evidence and what is one function: the table is one function, one edit at a time. The rule follows from the
compiler's allocation passes; in a smaller homemade example the reassigned parameters did change registers, but still took `r1`,
because nothing else in its block needed that register first. decomp-repair #7415 has `thumb_bit_mask_into_dead_parameter`.
