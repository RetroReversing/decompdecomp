---
title: One global read as a scalar, stepped and clamped as a record member
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 765-instruction N64 sound options menu steps a global volume and clamps it, `G += t / 20; if (G < 0) G = 0; if (G >
250) G = 250; f(h, G);`, and reads G again further on. The target builds G's address once for the first block
(`lui $a1, %hi(G); addiu $a1, $a1, %lo(G); lw $v1, 0x0($a1)`, `bgez`, `slti`) and loads it straight through `%lo(G)`
everywhere else.

- G a scalar everywhere: 2375 (the block has no address register).
- G a one-word record everywhere: 635 (a later read shares one address register, which takes an `$s` register and
  renumbers the others).
- G a scalar, and `((Word *) &G)->v` in the step, the clamps and the call right after them: 0.

GCC 2.7.2 uses a scalar's own MEM with the symbol in it, but forces a member's address into a register, and cse then
shares that register. So the form is per use, not per declaration. A pointer local (`s32 *v = &G;`) gave 3230 at best
and a static inline clamp helper 11235. Library rule: `stepped_clamped_scalar_first_member`
(RetroReversing/decomp-repair#8299).

From the same function: `if (old == 0) { if (new != 0) start(); } else if (new == 0) stop();` followed by `if (new != 0)`
lets GCC thread the first test's jump past the last one. The target did not thread it, and `if (old == 0 && new != 0)
start(); else if (old != 0 && new == 0) stop();` is what it had (645 -> 635 as the only change).

One function, with controlled variants of the declaration.
