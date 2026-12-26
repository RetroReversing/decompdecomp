---
title: An || of two zero tests becomes one bitwise or; a ternary keeps its two branches (KMC GCC 2.7.2 -O2)
kind: finding
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What the code looked like.** Inside a longer `&&` guard, the target tests a global byte with `beqz` and then a
parameter with a second branch. m2c writes `(G == 0 || p == 0) && ...`.

**The change.** GCC 2.7.2's `fold_truthop` turns `||` and `&&` whose operands are simple comparisons into one bitwise
test: `sltiu`, `sltiu`, `or` and one branch. `(G != 0 ? p == 0 : 1) && ...` is the same condition and is not folded, so
both branches stay. In a 788-instruction N64 main loop this one spelling is 3342 -> 0 (isolated judge, everything else
exact). Swapping the operands (`p == 0 || G == 0`) is still folded: 265.

**The other way round.** Where the target has the `or`, writing `|` or `||` of two simple tests gives it. The same guard
has one of each: its last test is `(call() & 0x4000) == 0 | p == 0`.

**Evidence.** Controlled in one function by undoing the edit. decomp-repair rule: `defaulted_guard_member_or_ternary`.
