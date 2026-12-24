---
title: "old_agbcc: what a dead bit16 test stores when true decides which registers two handle resolves get"
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 370-instruction GBA actor behaviour with two handle resolves (one through a global, one through a `u16 *` member)
against one base value. Every row matched but the two loads: `ldrh r1, [r6]; adds r6, r1, r0` where the target has
`ldrh r6, [r6]; adds r6, r6, r0`. The `-da` dumps show combine folding the load into the add as
`(plus (subreg (mem:HI p)) base)`, which reload then gives a register of its own.

- A never-true `if ((u32)p & 0x10000)` between the load and the add puts them in two blocks and keeps the load in
  place. The test is gone from the output, but its body still counts in register allocation and in how far cse follows
  the code.
- With `p = 0;` as the body (the usual form): 5825 to 6485. With `global_handle = 0;` after the first load and
  `do { *slot = (u16 *)r; } while (0);` after the second (`r` a zero local): all registers right.
- Also needed: later reads of the member as `*slot`, and the zero local `r` passed to the inline setter that follows
  (the extra branches stop cse reusing the zero register for literal zeros).

Scores for (first test, second test, slot re-read, zero passed): none 20, all four 0, any three 30 to 2995.
`decomprepair`'s handle-resolve rules printed no child on the 20; repair request 1798084162-2268.

One function; which body each test needs is found by trying, not derived.
