---
title: old_agbcc loads straight into the copy when the copy follows the load at once
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 284-instruction GBA state routine under
old_agbcc `-mthumb-interwork -O2`. A relocated handle is read from a member (`t = o->member;`), copied (`q = (T)t;`),
the copy resolved and `t` tested later. The target has `ldr r0, [r0]` then `adds r6, r0, #0`; ours had
`ldr r6, [r0]` then `adds r0, r6, #0`: the same registers, loaded the other way round.

The source change, and the measured result before and after (scores, the judge used): a dead `res = 0;` (a scalar
assigned again in both branches below) between the two statements, app judge 10 -> 0. The likely rule is cse's: a
`(set q t)` that directly follows the insn setting `t`, with `q` living longer, swaps the two destinations (inferred
from the behaviour below, not read from a pass dump).

Failed experiments that would otherwise be repeated: `do {} while (0);`, `if (o) ;` and a store to a local that is
never used between the two statements stayed at 10; so did `q = t = read;`, `t = q = read;`, volatile reads, a
second temporary and identical `if`/`else` arms around the copy. Giving `t` a later use instead moved the later
`cmp` to the wrong register (20).

What is controlled evidence and what is one function: one function; three different dead assignments there
(`res = 0;`, another scalar `= 0;`, an earlier assignment of `q`) each gave the exact bytes.
