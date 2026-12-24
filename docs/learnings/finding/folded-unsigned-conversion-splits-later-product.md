---
title: Three equal unsigned float conversions, the first two folded to a literal and the third computed at run time
kind: finding
compiler: SN GCC 2.8.1 -O2 (sn-n64-281)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A set-up routine of about 300 instructions, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`.
One block of the target stores `li $v0, 0x400` twice with two separate `li`, stores a `0.5f` literal to a global, copies
it (`mov.s $f2, $f0`), loads `2048.0f`, multiplies (`mul.s`) and converts the product to `u32` (`c.le.s` against 2^31,
`trunc.w.s`). The 2^31 literal is loaded near the top of the block. 0.5f * 2048.0f is 0x400.

The rule:

- An unsigned conversion of a constant product folds, but its test against 2^31 leaves a branch and labels that go only
  after the cse pass that folded it. cse stops at a label, so each pass folds one conversion of a row and the next one
  waits for the next pass. There are two cse passes: the first conversion is folded by cse, the second by cse2, and the
  third is still a load, a multiply and a conversion at run time (read in the `-ds` and `-dt` dumps).
- By flow all of it is one basic block, so sched2 can move the 2^31 literal up over the earlier stores.
- The `mov.s` is no source variable. The third product reads the global again (`lwc1` up to the first scheduler's dump);
  the final code has a copy of the register just stored there instead. That fits reload's own cse; its dump was not read.
- So a literal store that equals the product beside such an unfolded product is itself the product, written out.

The source change, and the measured result before and after (scores, the judge used):

    p.a = 0x400; G = 0.5f; [copy guard]; H = 1.0f; t *= 2048.0f; p.b = 0x400; p.c = t;
    G = 0.5f; H = 1.0f; p.a = H * 1024.0f; p.b = G * 2048.0f; p.c = G * 2048.0f;

415 to 0 in the standalone judge, and matched in the app. The unguarded forms with literal stores score 2410, also to 0.
`p.a = G * 2048.0f` compiles to the same bytes, so the target does not say which factor the first store used.
decomp-repair rule `folded_scale_conversion_stores` makes this change.

In the same function, the last statement `return f();` after earlier `return 1;` arms scores 700 where the plain call
`f();` is exact (rule `tail_call_result_not_returned`); both callers drop the result.

Failed experiments that would otherwise be repeated:

- An identical-arm guard around the copy keeps both literals but splits the block, so 2^31 stays below it
  (docs/learnings/experiment/float-constant-product-copy-guard.md, which this entry answers).
- One or two `do { } while (0)` fences at every place in the block: 2405 at best, cse2 folds the product again.
- `2048.0f` in a variable set before the block: 1405 in every statement order, combine merges the copy into the `mul.s`.

What is controlled evidence and what is one function:

One function, matched. The fold order was read from this compile's dumps, not from a reduced test.
