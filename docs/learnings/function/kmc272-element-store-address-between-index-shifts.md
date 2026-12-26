---
title: An array's address loaded between the index's two shifts is one element assignment with the call in it (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

29 instructions: an `s16` index into a word array, a call, then a parameter times 6 or 5 by a global flag, plus the
call's result, stored to the element. The target has `sll $a0; lui; addiu; sra $a0`; ours `sll; sra; lui; addiu`.

The source change, and the measured result before and after (scores, the judge used):

| source | score |
|---|---|
| `p = &G[i]; b = arg1; t = f(); if (c) { v = b * 6; } else { v = b * 5; } *p = v + t;` | 60 |
| `G[i] = f() + arg1 * (c ? 6 : 5);` | 5 |
| `G[i] = arg1 * (c ? 6 : 5) + f();` | 0 |

The store to the element puts the address load between the shifts; the pointer local never did. The product written
first gives `addu $v0, $v0, $a0`. decomp-repair rule `element_pointer_scaled_arms_plus_call_one_statement`.

Failed experiments that would otherwise be repeated:

- The ternary round whole products, `c ? arg1 * 6 : arg1 * 5`: 1000 with `f()` first, 995 with it last (the parameter
  is extended in each arm).
- A base pointer local stepped by the index: 475. The element written after the `if`/`else`: 2200.
- `f() - -(..)`, a `u32` result, the factors swapped, at the 5 state: all 5. The result named by a comma expression: 840.

What is controlled evidence and what is one function:

One function. Why the element store orders the shifts so (the left side expanded before the call) is a hypothesis from
the scores, not read in the compiler's source.
