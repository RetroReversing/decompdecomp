---
title: A byte mask parameter kept in two registers is u8 (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function looked like: a 200-instruction grid test of eight angle arms, each testing three neighbouring cells against
a mask parameter and returning 1 or 0. The target keeps the mask in `$a2` for seven arms (`and $v0, $v0, $a2`) and in an unmasked
copy made in the first branch's delay slot (`move $t1, $a2`) for the last arm, operands the other way round (`and $v0, $t1, $v0`).

The source change (isolated judge, then the app): the saved m2c draft was 10945. Each arm typed as
`if ((D[i] & m) || (D[j] & m) || (D[k] & m)) { return 1; } return 0;` on `extern u8 *D` with a `u16` cell: 635 at the first
compile. `s32 m` as `u8 m`: 0, in the judge and the app. The likely reason (inferred from the pass dumps of the word version, not
traced for the byte one): a byte parameter is two values, the byte and its extension; one path of blocks shares the extension, a later
block extends the byte again, and both masks go because the other operand is a loaded byte.

Failed experiments: the mask as `u32` 635, `u16` 1135, `s16` and `s8` 1535; a local copy of the word parameter, before or after the
first test, 635 (one register all the same); the last arm as an inline helper 1305 to 1430; the first test wrapped round the whole
body 4255 and up.

What is controlled evidence and what is one function: one function. decomp-repair rule `byte_mask_parameter_second_register_u8`.
