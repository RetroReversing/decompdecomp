---
title: Two floats zeroed above a loop: a dead reset after the loop picks which one the zero is built in
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-27
---

What it looked like: a `for` loop over a float `t` beside an angle, both starting at zero, `ang = 0.0f; for (t = 0.0f; t < len; t += step, n++, ang += da)`.
Only register rows were left. The target builds the zero in the angle's register and copies it to the counter's, `mtc1 $zero, $f26; mov.s $f24, $f26; c.lt.s $f26, $f28`; ours built it in the counter's, `mtc1 $zero, $f24; mov.s $f28, $f24; c.lt.s $f24, $f26`.

The source change: the angle cleared again after the loop.

    ang = 0.0f;
    for (t = 0.0f; t < len; t += step, n++, ang += da) { ... }
    ang = 0.0f;

The store is dead and no instruction comes of it. Measured by the fast judge on a 1428-instruction N64 effect-slot updater, everything else in place: 65 -> 0 (13 register rows), and the app credited the match.

Likely mechanism, read in the compiler's source and not traced in a dump: cse.c (`make_regs_eqv`) prefers, of two registers that hold the same value, the one whose last mention comes later. The counter's last mention is the loop's bottom test, after the angle's step; the dead reset is later still, so the angle becomes the one the zero is read through, and the references that move with it change the order in which global.c hands out the saved float registers.

Failed on the way, all still 65: the angle's step first or last in the header, or as the body's last statement; a guarded do-while; `t = ang = 0.0f` with `len > t`. `while (1)` with a break: 2695. The angle set in its declaration: 1385.

What is controlled evidence: taking the reset out of the finished source gives 65, and the library rule `second_zeroed_loop_float_cleared_after_loop` puts it back for 0. That the original source had this statement is not known: it is a store nobody reads.
