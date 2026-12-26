---
title: A beql with the call's lui in its slot and an unfilled bc1f mean the last call is written in each failing arm
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

Two 149-instruction twins of an N64 game end in one `f(&G, H, 0x35, 0xA, 0x1E, 2)`, reached from several tests. The
target has a single `jal`, but the guard tests are `beql ..` with the call's `lui $a0, %hi(G)` in the slot, and the last
float test is a `bc1f` with a `nop` in its slot. m2c and the search write one shared call after two nested ifs.

The source writes the call and `return;` in each failing arm, and once more at the end:

    if (busy() != 0 && !(flags & 4)) { f(&G, H, 0x35, 0xA, 0x1E, 2); return; }
    ..
    if (t == 0 || !active || !(t->flags & 8)) { f(&G, H, 0x35, 0xA, 0x1E, 2); return; }
    ..
    f(&G, H, 0x35, 0xA, 0x1E, 2);

The copies come out as one block. Measured with the exact judge, all else equal: one shared call 850, a copy in either
arm alone 760, both copies 0. So one copy at a time looks like a small gain: add both together. Else arms
(`} else { f(..); return; }` on both nested ifs) give 0 as well, so the target does not say which of the two was written.

That the copies are joined by jump.c's cross-jumping is a reading of the output, not of the compiler's dumps. The library
rule is `shared_tail_call_into_both_failing_arms`; `cross-jump-literal-call-tails.md` has the switch-arm form.
