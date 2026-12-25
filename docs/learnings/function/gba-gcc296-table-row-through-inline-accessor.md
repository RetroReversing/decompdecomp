---
title: "GCC 2.96 on the GBA: a table row's address read through a static inline accessor, and four save-file functions around it"
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi, and -O1 with -O2's passes named
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: four Thumb functions of one save-file module (40, 82, 84
and 102 instructions), in a game that is probably GCC 3.0 at `-O2` (gba-gcc-296-near-misses-are-gcc-30). Each takes a row of
a table of 0x6000-byte banks, the row number read from a global record, and works on a 0x20-byte record in it. All four and
their copies 0x80000 further on are recorded at 0 under camelot-gcc.

The source change, and the measured result before and after (scores, the isolated judge):

1. **The row's address is a static inline's result** (40 instructions, any level tried):

   | `slot * 0x6000 + D`, then `+ (i << 5)` and `+ 0x5FFA` | score |
   | --- | --- |
   | `&D[G->slot][i]`, `D[G->slot] + i`, a flat byte array | 690: the products are folded into `((slot * 3 << 8) + i) << 5` |
   | a pointer local for the row | 645: kept apart, other registers |
   | `(void *) ((s32) D[G->slot] + (i << 5))` | 455 |
   | `static inline Ent *bank(void) { return D[G->slot]; }`, then `bank() + i`, `(u8 *) bank() + 0x5FFA` | 0 |

2. **A flag test masked and compared as bytes** (82 instructions, `-O2 -freorder-blocks`): with a word parameter `mask`,
   `(p->flags & mask) == (u8) mask` is 1170 (`ldrb r3; ands r3, r6`), `(u8) (p->flags & mask) == (u8) mask` is 0 (`ldrb r2;
   adds r3, r6, #0; ands r3, r2`). A `u8` parameter is 2010, the test in an inline helper 1930.
3. **A record on the stack used by a loop and once after it** (84 instructions, `-O2`'s passes at `-O1`,
   gba-gcc296-o2-passes-at-o1-keep-the-constant-arm): the loop reads `q->blocks`, the return value after it `e.blocks`. With
   `q->` in both, gcse keeps the loop's load for the second read (220); written through the record itself the target's second
   `ldrh` comes out. The index passed as `(u16) b` to a callee that takes a word adds the reference that gives `b` the first
   saved register (1720 -> 0 with the rest in place), and `q = &e; q++; q--;` gives the pointer GCC 3.0's priority (105 -> 0,
   gba-gcc296-frame-address-priority-of-gcc30).
4. **A work buffer by name** (102 instructions, the same profile with `-fstrict-aliasing`): `0x02033030` as a number 2300,
   `extern u8 D_02033030[];` 0. Here strict aliasing is needed: 800 without it.

Failed experiments that would otherwise be repeated:

- Function 3 at plain `-O2`: nested `if`s, `goto`, a shared `ret`, labels between the arms: none keeps `movs r0, #0` below the
  compare (2030 at best). `ifcvt.c` moves any one-instruction arm at `-O2`; go to the `-O1` profile first.
- 1169 combinations of its locals' types, loop forms, helper prototypes and inline helpers stayed at 105 without `q++; q--;`, and
  so did about 60 single flags.
- For function 3 `return` in each arm instead of one `ret` with a `goto` is 205.
- Function 4 with the work nested in `if`s instead of behind returning guards: 1020 or more.

What is controlled evidence and what is one function: the edits were judged one at a time from the exact sources; each shape is
one function and its copy. The first and the second are decomp-repair's rules `thumb_global_row_address_inline_accessor` and
`thumb_flag_test_both_sides_byte`; the third has no rule yet. The pointer stepped up and down is a lever for 2.96, not the
original's C: under a scratch GCC 3.0 `-O2` the plain C gave the target's registers.
