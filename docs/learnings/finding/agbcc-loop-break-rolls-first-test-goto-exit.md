---
title: agbcc rolls a do-while's first exit test to the end of the loop unless the exit is a goto
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

Two GBA EEPROM save loops of 72 instructions: `do { count = round_up(len); if (!check(buf, count)) break; } while (++i <= 2);`.
The target rounds up in two registers (`lsrs r2, r1, #3; adds r3, r2, #0; lsls r0, r2, #3; cmp r1, r0; ble; adds r3, r2,
#1`) and tests in written order. Drafts with a count local had one register for both (`adds r2, #1`), 240.

**The rounding.** Written as the ternary argument `(len > len / 8 * 8) ? len / 8 + 1 : len / 8` of a callee declared with a
`u16` parameter (its own matched C), the quotient and the count stay apart. With the prototype `s32` or `u32` the same
source leaves the length and the quotient in other registers (475 against 70, 325 against 80).

**The loop.** With that ternary, the `break` form scores over 3,000. `expand_end_loop` (stmt.c) looks for a jump to the
loop's end label and moves everything up to it behind the body, with a jump into the loop's end. A `goto` to a label after the
loop is not that end label, so `if (!check(..)) goto done; .. while (..); done:;` stays as written (so does a loop
made of a label and a `goto`). `for`, `while (1)` and `&&` in the condition all roll.

**The registers.** What is left (the buffer in `r5` for `r4`) is the allocator's order, and `fence_solver.py` gives 0 with
six to eight one-shot loops on one statement that uses the buffer. decomp-repair rule `thumb_round_up_count_ternary_argument`
does the first two steps.

Failed: `static inline s32 pages(s32 len)` with two returns (240, the solver finds no plan), `u16 len` in the inline under a
`u32` prototype. The one-shot loops are scaffolding: which use of the buffer gave it the weight in the original is not known.
