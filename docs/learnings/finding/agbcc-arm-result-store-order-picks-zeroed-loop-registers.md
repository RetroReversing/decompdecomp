---
title: agbcc_arm: the order of two result stores decides which register each zero-initialised loop variable gets
kind: finding
compiler: agbcc_arm -mthumb-interwork -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags: ARM code with `first`, `last` and `count`
set to zero (`mov r1, #0; mov ip, r1; mov r5, r1`), updated in a `for` loop, then stored with one `stmib r0, {r1, ip}`.

The source change, and the measured result before and after (scores, the judge used): write the stores as
`p->last = last; p->first = first;` (the member order is the other way round; the compiler still emits one `stmib`)
with a plain `for` loop: 75 -> 45 -> 0 (the app's judge).

Failed experiments that would otherwise be repeated: the order of the declarations and of the zero assignments each
fix either the initialisation or the loop registers, not both (75, 665).

What is controlled evidence and what is one function: one function; the store order was changed alone (75 -> 45).
