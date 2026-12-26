---
title: Two guards that each carry the failure block, not one || test, mask a parameter again for the later call
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 143-instruction N64 song starter with two `u16` parameters, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2` (the
profile unchanged). It compares each parameter with a saved halfword, and when it differs stores it and calls a loader;
either loader failing runs one block of six constant stores and returns. m2c joined both into `if ((A && (.., call == 0))
|| ((t = arg2 & 0xFFFF, B) && (.., call == 0))) { FAIL; return; }` with one shared `t`. Saved best 365: the target masks
the first parameter into `$a1` and masks it again (`andi $a1, $s1, 0xffff`) for a call in the second guard; ours kept the
first mask in `$s0`. In the target the first guard's `beqz` jumps forward to the block the second guard falls into, both
with `ori $v0, $zero, 0xffff` in the slot.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge`, then the app's verdict (0):

| source | score |
| --- | --- |
| saved best | 365 |
| the masks (or the plain parameters) in place, still one `||` test | 385 |
| two guards, one `goto` exit inside the second | 385 |
| two guards, a `goto` exit at the function's end | 1975 |
| two guards, each with its own copy of the block, a mask local kept | 365 |
| two guards, each with its own copy, no mask local | 0 |

jump2 cross-jumps the copies into the one block the target shows. Until then cse sees a guard that ends in a return, and
does not carry the first mask past it (read from the result; the pass was not isolated).

decomp-repair rule `or_guard_chain_own_failure_exit` (#6481) gives the whole change as one child: 365 -> 0.

Failed experiments that would otherwise be repeated:

`(s16)` on the call's argument (500); reading the just-stored global back in the call (385, no effect); all library
families from the saved best, 400 judged children (365).

What is controlled evidence and what is one function:

One function; the table's rows are controlled on it.
