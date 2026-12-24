---
title: A list cleared then refilled in a loop: unrotated while (1) loops, one counter per loop and a channel parameter passed on as s32 (1898 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 125-instruction N64 method (SN GCC 2.8.1) that makes three virtual calls (vtable entry 14, `this` adjusted by the
entry's delta), clamps a count, unlinks up to 12 table nodes until the list head is empty, then appends one node per
counted entry and initialises it, or initialises a single default entry from a copied four-word constant.

A typed rewrite replaced the m2c draft (saved best 1898). The append is a `static __inline__ push_back` with five
`{ void *p; s32 pad; }` slots and the head pointer, as in `list-append-then-iterator-search-held-address.md`.
Measured with the app's judge:

- `for` loops with `&&` tests: 3450. GCC rotates them; the target tests at the top, so both are `while (1)` with
  `break`. With the clamp written `f() >= max ? (u16)p->total : f()` (the arm order gives the `bnez`): 1825.
- a counter of its own for the unlinking loop (it lives in `$a1`, not a saved register): 900.
- the method's channel parameter and the callee prototype both `s32`, though the callee's matched C takes `s16`: 0.
  With `s16` the caller passes `sll; sra` where the target moves the register.

The library closes the typed rewrite from 1825 by itself (`counted_for_head_test_endless`, `narrow_widening`,
`narrow_parameter_prototype_unprototyped`, `arm_private_rename`). It does not get there from the m2c draft.

What is controlled evidence and what is one function: one function.
