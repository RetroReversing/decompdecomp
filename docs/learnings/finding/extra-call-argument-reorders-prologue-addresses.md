---
title: a false extra call argument reorders the prologue's stack addresses
kind: finding
compiler: SN GCC 2.8.1 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

A 120-instruction N64 task-dispatch function (SN GCC 2.8.1 -G0 -mips3 -O2) stuck at 240: only prologue order differed,
the target computing `&dp` (`$a2`) before a global's `lui` and `&sp` (`$a1`) after its first load. The cause was not in
the prologue: a later call passed a second argument to a one-parameter SDK routine (`osSpTaskLoad(p + 0x10, p)`).
Dropping it gave 0; the library's `trailing_argument_and_feeder_drop` does it in one step.

Failed (all 240 to 251): statement, declaration and state-expression orders, pointer locals for the addresses, struct
and array locals, static inline wrappers, every compiler profile. Run `prove_chain.py --families all` before shaping
a prologue by hand. One function; the order effect is an observation, not a controlled test.
