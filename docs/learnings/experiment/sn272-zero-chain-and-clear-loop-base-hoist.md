---
title: a run of cleared globals as one chain, and a clear loop's table address that loop.c still hoists (SN GCC 2.7.2)
kind: experiment
compiler: sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function looked like: a 184-instruction N64 game loop, `for (;;)` with a run of cleared globals, a clear loop over a
table of 28 halfword pairs, then a retry loop. The target forms some of the globals' addresses in `$a3`, some in `$v0`.

What helped (fast_judge): the three zero statements as one chain, 30 -> 10. In `A = B = C = 0` only the innermost target's
address (C) is short-lived; the others live long enough for loop.c to hoist them out of the outer loop, and reload forms them
again in `$a3`. 360 orders and partitions were tried; four give 10. decomp-repair rule `zero_statement_run_one_chain`.

What is left at 10: the table's address is `lui $v0; addiu $v1, $v0` in the target and `lui $v1; addiu $v1, $v1` in ours. Ours
is hoisted out of the outer loop, spilled and formed again by reload. From the `loop` dumps (`move_movables`: an insn moves
when threshold * savings * lifetime >= insn_count, doubled for each register an inner loop already moved):

- index form of the clear loop: the address has life 15 and moves (46 * 15 = 690 against 278). It needs two more doublings.
- pointer walk (`p++`): the address stays, as in the target, but the `%hi` of a flag cleared after it (43 * 2 * 2 = 172
  against 135) and a -1 of the retry loop now move: 1060. It needs one more doubling before the flag.

Failed experiments that would otherwise be repeated: the table as a record member, from a neighbouring global, or as a
literal address (10 at best, 962 and worse as a literal), an element pointer in the loop (10), base pointer locals (690),
a separate counter (450), C++ (10), zero locals, an unsigned compare (210), `do { } while (0)` fences.

Solved since: a `do/while` clear loop with three arms in the retry loop, 10 -> 0. "It needs two more doublings" above was wrong:
only the `la` has to stay, and two more insns and a shorter lifetime do it (finding/sn272-clear-loop-address-stays-by-two-insns.md).

What is controlled evidence and what is one function: one function.
