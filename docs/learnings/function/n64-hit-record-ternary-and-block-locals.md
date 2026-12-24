---
title: gcc 2.7.2 -g hit record setup: block locals, a ternary negate and a held member pointer
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 315-instruction N64 function that fills two records of one layout from two objects (vector length, dot products,
a clamp, then a call per record). Best recorded attempt: an m2c draft at 9451 (8610 under the profile its matched
neighbours use). A typed rewrite with record structs scored 4915 under that profile.

The source changes that reached 0 (app judge, per-function profile applied through a compiler trial):

- A member pointer stored and then read through again (`R.body = a->body; R.kind = a->body->kind;`) held in a local.
- `x = v; if (!(side >= 0.0f)) { x = -v; }` written as `x = (side >= 0.0f) ? v : -v;` with the dot product in a local
  first. The dot product inline in the ternary's condition is far worse (2060).
- In each arm of an `if`/`else`, two scaled values computed into locals of the arm's own block before the two global
  stores. Stored directly, or through function-level locals, the arms share float registers and are cross-jumped.

Failed: an `if`/`else` for the sign (2790), `side < 0.0f` (1000), negating the stored field (200).

Controlled evidence: decomp-repair's `stored_member_pointer_shared_local`, `float_store_guarded_negate_ternary` and
`arm_paired_float_store_locals` chain from 2790 to 0 on this function; no other function has been measured.
