---
title: A box's eight corners against a cone, drafted as one comma chain (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 368-instruction test, eight copies of one block: a corner less the eye into a `Vec3`, its squared length from a call, its dot product with
the direction, and `return 1` when the dot is positive and its square is at least the limit times the length. m2c drafts it as one `if`
of comma expressions, and that draft was the saved best (1947).

- Eight plain blocks with `return 1`, 400 at the first compile; `if (dot > 0.0f) { if (dot * dot >= k * d) { return 1; } }`, the square
  written first, 280.
- What was left was the prologue's order: `andi` before `mtc1 $zero, $f20`. The flag is cut in a statement of its own and the default and
  its override sit in a `do { } while (0)` (0): finding/gcc272-sched1-birthing-insn-pins-flag-cut-to-branch.md. The match relies on that fence.
- An inline helper for the block is far off: 4220 on a `Vec3 *`, 9450 on three floats.

decomp-repair #6693: 1947 -> 400 -> 280 -> 0 from the draft with three rules.
