---
title: A byte parameter read only after the first call, its stored mask a value of its own (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

28 instructions, two parameters, two calls. The first parameter's `andi` came before the saved register's store in our
prologue (`andi $v0; sw $s0`), after it in the target (`sw $s0; andi $v0`). The best copied the second parameter to a
`u8` local at the top (`b = arg1;`) and used one scratch for the stored mask and the tested one.

The source change, and the measured result before and after (scores, the judge used):

| edit | alone | together |
|---|---|---|
| `b = arg1;` moved below the first call, where it is first read | 430 | 0 |
| the stored mask in a local of its own (`x = b & 0xFF; G = x; v = b & 0xFF; if (v != 0)`) | 60 | 0 |

60 -> 0 in the app. The parameter typed `u8` and read directly, with the second edit, is 0 too. decomp-repair rule
`byte_parameter_read_after_first_call_mask_split` makes both edits; from the plain form (430) the older
`reused_temp_split` also reaches 0.

Failed experiments that would otherwise be repeated:

- The library's 318 children of the best, under `-mfp32` and `-mfp64`: none below 60.

What is controlled evidence and what is one function:

One function. Each edit alone and both together were measured on it; the scheduler's reason was not traced.
