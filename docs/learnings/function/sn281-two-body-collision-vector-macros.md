---
title: sn281 two body collision vector macros
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 939-instruction N64 collision response
between two records of one array (stride 0xC8), nearly all `ldc1`/`mul.d`/`sub.d`/`sdc1`, frame 0xC0 with five
three-double vectors, two table lookups through `trunc.w.d` and a clamp to 0..0x3F. The saved best was m2c's draft with 60
`temp_ft*` locals: 31828 on the function's own profile (-mfp64), 29002 under the profile that matches, sn-n64-281 -G0 -mips3
-O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32, set for this function only.

The source change, and the measured result before and after (scores, the judge used): the app's judge, each step from
the one before.

- Written from the target with the record type and the vector macros (copy, cross, dot, scale, compound add) of its matched
  one-body sibling, `frameRecs[i].member` at every use, pool doubles as literals: 895 at the first compile (6596 with
  -mfp64: the target only uses even float registers and loads an f64 argument with a `mtc1` pair).
- An early exit that shares the `else` arm's `f = 0.0;`. As `goto L;` into the `else`, jump.c turns the test round and
  branches straight to the assignment. With `f = 0.0; goto past;` in its own arm, the target's `bc1f work; j zero; nop`:
  895 -> 95 (decomp-repair `goto_else_constant_own_arm`, #5664).
- The scalar locals: one local for each dot product and the table product that follows it, and one for the time
  fraction and the later closing speed: 95 -> 0. Moving either table product alone gives 20 where neither gives 90.

Failed experiments that would otherwise be repeated: a local of its own for every scalar (1790 to 1930 against 800 with
the locals shared, all before the clamp was fixed); the clamp's arms in the other order (`if (!(f > max)) { .. } else { f = max; }`)
with the `goto` kept (550 against 800); nesting the rest of the arm in an `else`, as `else_head_goto_copy` does (670 against 800).

What is controlled evidence and what is one function: one function. That the two copies of `f = 0.0;` are merged by
cross-jumping after the jump pass has fixed the test's sense is read from the output, not from a pass dump.
