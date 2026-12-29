---
title: offroad staged shift and float element add
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-29
---

A 190-instruction N64 function (offroad-2 `func_80313704`), `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`. The recorded
best under the function's earlier profile was 1230; the same kind of source scored 25 once judged with `-g`.

The source changes, judged by the app's standalone judge (25 -> 0):

- `v = ((s32) (v - f(x)) >> 1) + 0x100;` as `v -= f(x); v >>= 1; v += 0x100;` (25 -> 10 alone). The three rows were the
  difference and shift done in `$v0` instead of the local's saved register.
- `P->f = TABLE[*i] + P->f;` as `{ f32 element = TABLE[*i]; P->f += element; }` (25 -> 15 alone). The other spellings
  (`+=`, either operand order, the field read into a local) left the float registers exchanged.

Repairs: decomp-repair rules `shifted_difference_plus_constant_stages` and `float_element_staged_compound_add` (#8082);
`prove_chain.py --families all` found no child from the 25 source before them.

One function; an observation, not a controlled test.
