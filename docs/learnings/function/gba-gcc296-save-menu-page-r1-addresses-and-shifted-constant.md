---
title: a GBA save menu page: far addresses built in r1, and a zero loaded between the halves of 0x100 (GCC 2.96)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 222-instruction Thumb menu page. It moves a cursor
with wrap-around, then a `switch` on the row compares a stored save's size and copies it back through a fixed work buffer. m2c's draft was 8455 under
the project's flags.

The source change, and the measured result before and after (scores; isolated judge, then the app recorded 0):

| step | score |
| --- | --- |
| typed records, the global record pointer read by name at every use, a real `switch` | 2495 (95 under a scratch GCC 3.0 `-O2`) |
| `s32 *c = &G->count; *c = f(x);`, one callee `void` | 700 |
| two early `return 3;` as `goto` to the last case's `return 3;` | 170 |
| `do { } while (0);` after that store | 110 |
| the record pointer itself stepped to the member (`c = (s32 *)G; ..; c += 0x47;`) and the buffer's block address in a local | 95 |
| both far buffer addresses through one pointer local, last used as a call's second argument | 60 |
| `0x100` in a local set in an earlier block, and that callee returning `s32` | 0 |

What the compiler's dumps (`cc1 -da -fsched-verbose=5`) say about the last two:

- A local set several times is allocated by global.c, which honours its preference: the copy into the second argument makes it r1 everywhere.
  The first argument needs its own local set before it, or the two argument loads change places.
- `movs r2, #0x80; movs r1, #0; lsls r2, r2, #1`: at equal priority the scheduler prefers the insn with more dependents, then the earlier one.
  A constant written in the call has a value of its own, set ahead of all argument registers, so the zero comes last. Set in an earlier block, it is
  propagated into r2's own load, behind the zero's.
- A `void` callee only clobbers r0, so the next call's first argument still depends on ours and raises its count. A callee that returns a word sets r0.

Failed experiments that would otherwise be repeated:

- The last two edits alone: 60 each. The constant's local set in the same block: 60 (its `void` form).
- A plain local for the record (`g = G;`, every member through it): 4435 with the store written plainly, 3780 with the member's address in a local.
  The target forms `g + 0x90` twice; one local lets the compiler share it.
- The third `return 3;` as a `goto` too: 690. The stepped pointer without the block address in a local: 2205.
- 21 fences, argument types and return types around the last call pair: none under 60.
- `-O1` with the `-O2` passes named, `-fno-gcse`, `-fno-strict-aliasing` and `-fno-regmove` on the 700 form: 700, 2105, 2845, 720.

decomp-repair: `thumb_base_offset_addresses_through_argument_pointer` (95 -> 60) and `thumb_shifted_constant_argument_head_local` (60 -> 0),
RetroReversing/decomp-repair#5729. The steps from 700 to 95 are on the repair list.

What is controlled evidence and what is one function: every row is one edit on one function. The stepped pointer, the fence, the shared pointer local and
the early constant are levers for GCC 2.96, not the original's C: GCC 3.0 comes within 95 of the target without them, and the game is probably
built with it ([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
