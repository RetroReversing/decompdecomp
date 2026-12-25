---
title: An m2c draft stuck in the thousands under IDO 7.1 was exact under its neighbour's IDO 5.3 profile once its temporaries were inlined
kind: function
compiler: ido-5.3 -O2 -mips2
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 1673-instruction results-screen drawer (N64): two `switch`es of `drawCountLabel`/`drawTargetCounter` calls and two text
tails. Its saved best was the m2c draft at 3781 under `ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff
649,838,712` (3900 under ido-5.3). A sibling in the same file with the same idioms had just matched under `ido-5.3`.

The source change, and the measured result before and after (scores, the judge used):

All judged in isolation under ido-5.3, same flags; together 3900 -> 0 (then saved as a per-function profile):
- every m2c temporary written inline at its uses (`t = p->a; u = 0x3E8 * t; f(.., u, .., u)` -> `f(.., p->a * 0x3E8, .., p->a *
  0x3E8)`) and the 26 declarations dropped: uopt shares the values itself, and each declared word is frame (0xB8 -> 0x50);
- a fourth `formatText` argument m2c read out of a live `$a3` dropped;
- `setTextScale(0.0, 1.0)` -> `(1.0, 1.0)`: `mtc1 $at, $f13; mtc1 $zero, $f12; jal; mov.d $f14, $f12` is one double twice;
- a callee's missing argument added (`signatures.py` names it), and an argument the target leaves in `$a0` kept.

Failed experiments that would otherwise be repeated:

The same source under ido-7.1 scored worse than the draft (4844 with one extra pointer local), so no step shows as progress
under the old profile. A `Rec *p = arg0;` local costs 8 bytes of frame at `-O2`: use a cast macro.

What is controlled evidence and what is one function:

One function; the edits were applied together, not measured one by one.
