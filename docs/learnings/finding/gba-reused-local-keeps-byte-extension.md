---
title: a reused local keeps a byte's zero extension (old_agbcc combine)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 706-instruction screen-drawing function. A byte is loaded with `ldrb r1`, range tested
(`subs r0, r1, #1; lsls; lsrs; cmp r0, #2`), and then zero extended again (`lsls r0, r1, #24; lsrs`) before it
is compared. Plain C gives `adds r0, r1, #0` there: `combine` knows the upper bits are zero.

The rule, from `get_last_value` in combine.c: a register set only once keeps its known value everywhere. A register
set more than once loses it past a code label, and `combine` then uses the bits all its sets can produce. So the
extension stays only when both hold:

- the `s32` local holding the byte is also set elsewhere from something wider than 8 bits, and that set is live.
  Here the same local took the `u16` key state of the final wait loop: `kind = D_03004FD0;`.
- a label lies between the load and the extension that leaves no code: `if (kind) x = 0;` where `x` is dead there.
  The whole compare and store are deleted after `combine` has run.

Judged by the app's judge: 550 before, 0 with both edits and the wait loop written as a backward `goto` (a
`do`/`while` let the loop pass hoist the key address once the local took the read; see the rule `wait_loop_as_goto`).

Failed experiments that would otherwise be repeated: a `u8` or `s8` local, casts, a `volatile` load, a second set
that is dead (`kind = -1`, deleted before `combine`), a label with a single-set local, loop and compiler flags.

What is controlled evidence and what is one function: each of the two edits was removed on its own and the
extension was lost again, on this one function and on small test functions compiled with the same compiler.
