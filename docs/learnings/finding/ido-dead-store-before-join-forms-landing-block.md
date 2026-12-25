---
title: IDO -O2 a dead store before a join makes uopt reload in a landing block
kind: finding
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A large N64 enemy update: the target loads a field in a block of its own before a join, copied into the delay slots
of branches to it; ours reloads at the join.

The source change, and the measured result before and after (scores, the judge used):

A store to a local nothing reads, after an if/else chain or switch and at the end of its branches: 12971 -> 5191
(the app's judge). Not exact: other causes remain. decomp-repair `join_dead_store` offers these
(RetroReversing/decomp-repair#5920).

Failed experiments that would otherwise be repeated:

An empty `else {}`, or a `switch` in place of the if chain, gives different code. Which dead statement is used
(`i = 0;`, `mgr = 0;`) makes no difference.

What is controlled evidence and what is one function:

The two sources differ only in those stores. One function; why uopt forms the block is a hypothesis.
