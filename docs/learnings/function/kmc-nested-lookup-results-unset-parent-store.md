---
title: kmc nested lookup results unset parent store
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: observation
date: 2026-12-26
---

A 103-instruction script command that looks up objects through three nested calls (`find(list(p), id(arg, n))`, then its
object) and links them. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`.

m2c drafted the finder as `void` and passed a local nothing sets (`unset_v0`) to the next call, though the target has
`jal find; ...; jal object; move $a0, $v0`. The draft also stores through a `saved_reg_s4` nothing sets.

The source change, by the app's judge (767 -> 0): the finder returns `s32` and its call is the next call's argument at all three
places, the unset saved register is the local the other arm loads into `$s4`, and the word store between the three float
differences goes last (60 with it in m2c's place).

The arm really stores through an unset `$s4` in the target: the only write of `$s4` is in the other arm. That is the game's own
uninitialised read, so the C keeps it and the compiler's "might be used uninitialized" warning is right.

One function; decomp-repair's `void_result_next_call_first_argument` (extended to a result stored in a member),
`store_adjacent_gather` and `m2c_saved_register_local` reach it from the draft: 767 -> 75 -> 15 -> 0.
