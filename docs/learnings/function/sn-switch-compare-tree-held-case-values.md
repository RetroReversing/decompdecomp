---
title: A switch's compare tree reading its case values from saved registers (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 189-instruction N64 menu filler, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`: three counted loops
filling a record table, a run of formatting calls, then a dispatch on 0..3. The target sets `addiu $s0, $zero, 2` and
`addiu $s3, $zero, 3` around the last `jal` before the dispatch and compares with them (`slt $v0, $s5, $s0`,
`beq $s5, $s3`), saving one more register than a `switch` needs.

The source change, and the measured result before and after (scores, the judge used):

App judge's own compile (`fast_judge.py`). Typed rewrite with a `switch` and one loop counter: 1673. Writing the
dispatch as GCC's own compare tree (`== one` first, then `< two`, `== two`, `== three`, each a `goto` to an arm after
the tree) with `one = 1; two = 2; three = 3;` set in locals before the last call: 95. Giving a consecutive loop its own
counter (the library's `loop_counter_fresh`): 0. The repair is decomp-repair's rule `switch_held_case_values`.

Failed experiments that would otherwise be repeated:

A plain `switch` (1578 with separate counters) and an `if`/`else` chain over the same locals (3210) never hold the
values across the call. `s16`, `u8` or `volatile` locals, `const s32`, and initialisers at the declaration are all far
worse. Where the three assignments sit among the preceding calls does not matter; after the last call it does.

What is controlled evidence and what is one function:

One function. The locals are scaffolding that reproduces the bytes; the original spelling is not known.
