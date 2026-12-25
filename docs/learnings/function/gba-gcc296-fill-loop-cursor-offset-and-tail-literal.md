---
title: A sprite reset, GCC 3.0 code under GCC 2.96: fill loop as cursor and offset, zero in the offset's local (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strength-reduce
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 126-instruction Thumb function that fills OAM with a
hidden sprite, does the same to 64 records behind a global pointer, clears two words after them, sets a third and copies five palettes or
tiles with a matched helper. Plain typed C (`G->oam[i].a0 = 0x20A0; ...`) is exact under a scratch GCC 3.0 `-O2`, once one pointer
local serves both the first loop and the copies (105 -> 0 there). Under 2.96 the same C is 8840, or 7860 with `-fno-strength-reduce`.

The target's second loop keeps a cursor for the first two members and an offset added to the base for the others:
`adds r3, r0, r1; strh r6, [r1, r0]; ..; strh r4, [r3, #2]`. 2.96 reduces both addresses to pointers, or neither with the flag.

The source change, and the measured result before and after (scores, the judge used): the isolated judge with the flags above, then the
app recorded 0 for the function and its copy at another address.

| step | score |
| --- | --- |
| cursor and offset written out, `*(u16 *)(off + (s32)g) = K` | 2425 |
| `pp = &G; v = 0x20A0; g = *pp;`, the first constant in a local | 1950 |
| the zero in `off`, reused after the loop | 1920 |
| `v` set after `g`, and `w = &st->x; off = 0; *w = off;` | 60 |
| the last call's symbol as a literal in a local set at the head | 0 |

The rules, read in the dumps (`-da -fsched-verbose=5`):

- Reload picks its registers in turn, from the set it had to spill for. A constant for `ip` set after the base, and a zero set after
  the address it is stored to, give both compilers the same reloads (r1, r3, r0, r1). In 2.96 a zero set earlier holds r1 through them.
- A struct member store of a constant loads it as a word, a store through `u16 *` as a halfword from the pool.
- A costly constant argument goes into a register before r0 is set. After the last call no later instruction breaks the scheduler's
  tie, so its load goes first. A literal set in an earlier block is propagated into the argument's own load, after r0.

Failed experiments that would otherwise be repeated:

- For the last row: `do { } while (0)` round the last call or before it 220, round the last two 150, round all five 470, after it 60;
  the callee returning `s32` 300; a symbol, not a literal, in the head local 4410.
- `-fno-gcse`, `-fno-regmove`, `-fno-expensive-optimizations` and `-mno-sched-prolog`, each added: 60.

What is controlled evidence and what is one function: each row is one edit (the fourth, two) on one source. The locals are levers for
judging 3.0 code under 2.96, not the original's C.

decomp-repair #5756: `thumb_global_halfword_fill_cursor_and_offset` (7860 -> 60) and `thumb_symbol_argument_literal_head_local` (60 -> 0).
The GBA profile probe does not try `-fno-strength-reduce` yet (on the repair list).
