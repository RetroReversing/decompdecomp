---
title: agbcc adds a byte counter before two loops and truncates it after them when the source steps it after them
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

A 488-instruction GBA state machine with palette fades: two loops over 0xD0 colours, then a test of a `u8` step counter. The
target has `adds r7, #1` in front of the first loop (after its `i = 0`) and `lsls r0, r7, #24; lsrs r7, r0, #24; cmp r7, #0xB`
after the second.

**The rule.** The source is `for (..) {..} for (..) {..} if (++n > 0xB)` with `u8 n`. The sum is moved above the loops, the
truncation stays where the source has it. Written as the listing reads, `n++;` before the loops truncates at once,
and the counter and the state pointer swap `r7` and `r8` (70 rows). A `u32` counter with `n = (u8)n;` after the loops gets
the order right but not the registers (17 rows). Rule: `thumb_byte_step_before_loops_into_test` (8705 to 0 alone).

**The other steps**, all with globals as plain externs rather than literal addresses:
- a tail shared by two cases, written in both instead of reached by a `goto` (215 to 0): with the `goto`, code motion copies
  the scrolled global's address into the tail's register; family `goto_shared_tail`;
- `G += *(vu16 *)0x04000006 + f();`, not `f() + *(vu16 *)0x04000006`: the sum stays in the call's register (15 to 0);
- `G = flag ? 0x50 : 0x80;` loads `G`'s address again, since loop.c lifts only an address used in its own block.
