---
title: a matrix-to-quaternion routine from a typed rewrite (KMC GCC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 175-instruction rotation-matrix to
quaternion conversion (a trace test, else the largest diagonal element picks one of three arms), in an N64 racing game.
The project's flags lack `-g`; the target has the `nop` before each `mul.s` that `-g` keeps (per-function profile).
The m2c draft read a void `safeSqrt` (its result is in `$f0`) as an unset float and stood at 9547.

The source change, and the measured result before and after (scores, the judge used, app judge-worker, confirmed with
the app's `try_compiler` and `suggest`): a typed rewrite (`f32 safeSqrt(f32)`, a row record read `m[i].v[j]`) judged
7510 under `-g`, then:

- `u32 i` for the `switch`: the dispatch is `beq 1; beqz; beq 2` with no `slti` (a signed selector leaves child 0
  unbounded in `emit_case_nodes`); 7510 -> 3045.
- each arm's `x`, `y`, `z`, `w` as that arm's own locals, and every difference and product as one expression
  `(a - b) * s`; 3045 -> 200.
- each arm stores its own component first and then the others cyclically (`q[1], q[2], q[0], q[3]`); 200 -> 180.
- `const` on the matrix parameter: prologue save order; 180 -> 0 (`const_pointer_parameter`).

Failed experiments that would otherwise be repeated: a flat or 2-D array for the matrix folds `m[i][i]` to `i * 16`
where the target multiplies by 12 and adds `i * 4` (the row record keeps it); the same function without `-g` stays
near 2000 with only `nop`s missing.

What is controlled evidence and what is one function: one function. The chain fold is now the decomp-repair rule
`compound_chain_expression_all` (with it, `const_pointer_parameter` and `store_run_order` go 945 -> 0 from the
three-statement spelling); `unsigned_switch` already makes the selector change.
