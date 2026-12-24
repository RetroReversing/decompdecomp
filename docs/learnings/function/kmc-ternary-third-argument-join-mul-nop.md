---
title: A ternary third argument and the argument before it in locals give the join's `nop` before `mul.s` (KMC GCC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 326-instruction N64 boat racing game's vehicle update, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` (the matched
neighbours' flags; the function's own profile lacked `-g`). Saved best 6900 (m2c's draft).

The source change, and the measured result before and after (scores, the judge used):

The app's judge. A typed rewrite: 802. `v = 0.0f; if (t > 0.0f) v = t * 1.5f;` as `if`/`else`: 240 (without it the
0.0 is kept in a saved register and the frame grows). One float local for both the steering value and the height
read before a call: 200. The two rows left were a `nop` before `mul.s` and after `c.lt.s`, at
`f(p, h + (s32) (s * k), x > 0.0f ? (s32) (x * m) : 0, s * x * n)`. Holding the second argument and the choice in
locals first: 0 (decomp-repair `ternary_third_argument_select_local`, #5325).

Failed experiments that would otherwise be repeated:

- Line breaks inside the argument list: all 200.
- Only the choice in a local (`if`/`else` before the call): 1625, the second argument then comes after the join.
- The rule's block written on one line: 100.

What is controlled evidence and what is one function:

One function. The assembler's `nop` rule is in `finding/kmc-debug-label-mulmul-nop.md`.
