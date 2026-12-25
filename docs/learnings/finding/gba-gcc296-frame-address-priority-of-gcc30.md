---
title: GCC 3.0 code judged under GCC 2.96: a frame address gets 3.0's register priority when its pointer is stepped up and down
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 142-instruction Thumb function that erases a saved
file, in a game built by GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md). Typed C was exact under a scratch GCC 3.0 `-O2`.
Under 2.96 every instruction was right but two saved registers were exchanged: the record on the stack had `r6` and the loop's
counter `r7`, the target the other way round (`mov r7, sp`).

The rule: `update_equiv_regs` (local-alloc.c) doubles the live length of a register that is always equal to a constant or a
frame address, which halves its priority in global.c. GCC 3.0 adds the REG_EQUAL note that asks for this to every such set;
2.96 only honours a note cse already left, and `p = &buf` has none. In 2.96 `p = &buf; p++; p--;` leaves one: cse folds the
last step to the frame address and notes it. No code comes out. `&buf + 1` in one expression is folded too early and does nothing.

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for the function and its copy):

| C under 2.96 | score |
| --- | --- |
| without the steps | 90 |
| `b = &buf; b++; b--;` before the first use | 0 |

The live length went from 39 to 78 in the `.lreg` figures, the priority from 0.769 to 0.385, below the counter's 0.667. On another
open function of the game (two byte arrays on the stack) the same steps on one array gave 4085 -> 2675.

Also needed, each measured alone from the exact source:

- the callee called with `adds r1, r7, #0; mov r0, r8; bl` returns a word nobody reads: `s32`, not `void` (60 -> 0);
- the rest of the function inside `if (p->used != 0xFFFF) { ... }`, with the failing arm after it, not a leaving guard first:
  the second read of the member is then a copy of the first (200 -> 0, decomp-repair `branch_polarity`).

Failed experiments that would otherwise be repeated:

- `do { } while (0)` fences do not weigh references in 2.96 (its flow pass counts loops from the control flow graph):
  48 placements, none better than 90. `fence_solver.py` does not read camelot-gcc either.
- 108 type spellings of the loop's locals and callees, and a plain pointer local for the record: none better.

What is controlled evidence and what is one function: the note and the priorities were read in cc1's dumps and in both
compilers' sources. The steps are a lever for this compiler, not the original's C; under GCC 3.0 they are not needed.
decomp-repair's rules `thumb_frame_address_known_to_registers` and `thumb_direct_callee_returns_word` make the two edits.
