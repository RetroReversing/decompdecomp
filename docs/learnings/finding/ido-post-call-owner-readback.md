---
title: IDO reacquires an owner pointer after a conditional call
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 41-instruction N64 timer update conditionally makes a three-argument call, decrements the current owner's timer, and tests the timer's sign. The target reloads the owner global and timer on the call path, then rejoins the path that already holds them. When the timer expires, the function assigns a child global and merges in a pair of flags through that pointer.

The saved source used a fourth argument and held the owner pointer across the call, scoring 657. Using the verified call signature and direct typed global member accesses scored 0. Plain and compound updates and a scalar timer refreshed after the call also matched. An owner-pointer local reassigned on the call path scored 70. A temporary holding the child pointer scored 405, where the target materializes the child global's address to forward its value.

The successful sources use an unsigned decrement with a signed readback of the same word for the branch. This retains the target's modulo subtraction. The owner reload and direct child access matter independently of the syntax used to decrement the timer.
