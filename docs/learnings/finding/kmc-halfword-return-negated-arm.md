---
title: a halfword returned as it is or negated: beql with sll, negu then sll, one sra
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the case looked like: a signed angle difference in a 22-instruction function that ends `beql $a0, $zero; sll $v0, $v1, 16; negu $v0, $v1; sll $v0, $v0, 16; jr $ra; sra $v0, $v0, 16`. m2c drafts an s32 function with `r = d << 0x10` and `r = d * -0x10000` in the arms and `return r >> 0x10`.

The source change (isolated judge, then the app): an `s16` return type and `return neg ? -d : d;` with `d` an `s16`: 210 -> 0 from the saved best. From m2c's own draft it is 345 -> 50, and the last 50 is the difference computed before the test instead of in each arm.

Failed experiments that would otherwise be repeated: none of the variants with an s32 return type, an s32 difference or a u8 flag was exact, and neither was `if (neg) { return -d; } return d;` nor `if (neg) { d = -d; } return d;` with the right types. `if (!neg) { return d; } return -d;` is.

One function; decomp-repair rule `m2c_negated_shift_arms_halfword_return` makes the change.
