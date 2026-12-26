---
title: A sum tested through fabsf belongs to the float local the block below reuses
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

One register row left in a 69-instruction sphere against mesh test: `add.s $f0, $f1, $f0` in the target, `add.s $f0, $f0, $f1`
in ours, just before an `abs.s` and `c.lt.s`. The best had `if (fabsf(p->d + (a + b + c)) < r) { f32 dx = ..; .. f32 dz = ..; ..
dz = dx * dx + ..; }`. SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source: `dz = (a + b + c) + p->d; if (fabsf(dz) < r) { .. dz = z - face->z; ..`, `dz` one local of the function. 5 -> 0 in the
app's judge. decomp-repair rule `abs_test_sum_in_later_block_local` (#6281) makes this child from the best.

Failed: the operands turned round with no local, or with a local of its own, exchange `$f0` and `$f1` through the whole sum (40).
The block's other locals in place of `dz` give 75, 50 and 15; `fabsf`'s result held in `dz` as well 40. 3,748 permuter candidates
and the library's families had not left the plateau.

One function. The reason is a hypothesis from the allocation, not read in the compiler: a nameless result is tied by
local-alloc to the operand that dies in it, the long sum; a local two blocks use is a global pseudo, coloured after the
block's own values, so the last loaded addend gets `$f0` first.
