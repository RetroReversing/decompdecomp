---
title: A switch's return 0 arms sharing the final return (KMC GCC 2.7.2 -g)
kind: finding
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

A value function (a 483-instruction menu state machine, two nested `switch`es with jump tables) returning 0 from
almost every arm. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target ends each arm in `j` to one block with
`addu $v0, $zero, $zero` in the delay slot or at the label before `lw $ra`.

Writing `return 0;` in each arm judged 7955; the same source with `break;` (or `goto` to a final `return 0;`) was 0.
On the m2c draft the change alone took 10720 to 4425. Rule: `switch_zero_returns_goto_exit` (decomp-repair #5416).

Controlled on this one function: only the arm returns were changed between the two judged sources.
