---
title: a missing call argument can leave no set-up at the `jal`, only a compare temporary sitting in `$a0`; the callee's own code reads `$a0`
kind: finding
compiler: SN GCC 2.7.2 -O1
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 398-instruction N64 list drawer (SN GCC 2.7.2, `-G0 -mips3 -O1 -mgas -meb -mhard-float`) that reads a `u16` id per
entry, compares it with the previous one, indexes a table with it and calls a helper m2c drafted as
`s32 helper(void);` / `if (helper() & 0xFF)`. A typed rewrite was exact except three register rows, all the same value:

    target                      ours
    andi $a0, $s4, 0xffff       andi $v1, $s4, 0xffff     (the u16 `cur`, extended for `cur != prev`)
    beq  $a0, $v0, ...          beq  $v1, $v0, ...
    sll  $v1, $a0, 4            sll  $v1, $v1, 4          (&table[cur])
    ...
    jal  helper                 (an unrelated store in its delay slot: nothing sets `$a0` here)

The helper had no matched C and no prototype in the header, and its own target code starts by reading `$a0` before
anything writes it (`andi $v0, $a0, 0xFFFF` in the delay slot of its first branch).

The source change, and the measured result before and after (scores, the judge used):

`u8 helper(u16);` and `helper(cur)`: 615 -> 0 (the app's judge through `fast_judge.py`).

Why there is no set-up: with the argument, expand emits `(set (reg 4) (reg ext))` before the call, so the extension's
pseudo gets a copy preference for `$a0` in global.c, takes it, and the move is deleted as a no-op. Without the
argument the pseudo conflicts only with `$v0` and takes `$v1` (the shift's register). The only trace of the argument
in the caller is which register the compare's temporary sits in; the proof is in the callee.

`signatures.py` now reports it (`[callee-reads-argument]`: "callee reads $a0: missing argument 1", and the instruction
that left the value in `$a0` on the straight line into the call, back over conditional branches), and the Deep
Permuter's `callee_reads_unpassed_argument` (app/cross_function_repairs.py) proposes the argument from the function's
integer locals named just before the call, the ones of the width the target's setter shows first: its first child on
the C before the fix is the fix (0).

Failed experiments that would otherwise be repeated:

The check said "every call agrees" before this: an unmatched callee had no witness, and the call-site reader stops at
the branch between the `andi` and the `jal`. decomp-repair's `missing_call_argument_local` reads the same `andi` as
the register's last write but offers only locals m2c named after the register (`temp_a0`), so a renamed local (`cur`)
gets no child: its gate is the caller alone, which cannot tell an argument from a leftover. The second candidate
(`prev`, the other `u16`) scores 620.

What is controlled evidence and what is one function:

One function for the compiler behaviour (verified by the judge). The readers are tested on synthetic listings
(tests/test_mips_entry_arguments.py, tests/test_call_signatures.py, tests/test_cross_function_repairs.py): a callee
that writes `$a0` first, a varargs callee homing `$a1`-`$a3`, a callee with matched C and another processor report
nothing.
