---
title: a struct base that 2.96 keeps in ip needs -ffixed-ip -ffixed-lr, then the switch arms in the right order
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -ffixed-ip -ffixed-lr
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 350-instruction text-field key handler of a GBA cheat device: a `switch (key)` through a jump table (delete, cursor
left/right/up/down, and a default arm that inserts a character), every arm working through one global struct pointer
whose fields sit past offset 0x118. The code behaves like GCC 3.0 `-O2`, which the app has no pack for, so it is
matched under GCC 2.96 with a profile set for this one function.

The extra two flags stand in for a compiler difference; nothing suggests the game was built with them. For a pointer
used mostly in `add rX, base, #const` with constants that are multiples of 4, 2.96's register preferencing rates
STACK_REG cheapest (the `!k` alternatives of `*thumb_addsi3`; `t.i.17.lreg` prints `pref STACK_REG`), the pointer
finds no low register of that class and lands in `ip`. 3.0's dump of the same C prints no STACK_REG cost and prefers
LO_REGS. Without `ip` and `lr` to give out, 2.96 uses low registers too.

The source change, and the measured result before and after (scores, the judge used):

Isolated scores from `fast_judge.py`; the final one was then saved by the app as matched, 0
(`compiler_experiments`, `suggest(function, trial_id)`).

- best typed C, `-freorder-blocks` only: 6275; with `-fno-gcse`: 4190;
- the arms' forms searched again with `-ffixed-ip -ffixed-lr`: 50, registers only. In the winning form, the arms that
  store a call's result take the field's address first (`s32 *pos = &G->pos; *pos = f(G->col);`) and the default arm
  reads the global directly everywhere;
- in the delete arm, the shift loop reading the global instead of the arm's local: 45;
- the order of the switch arms: 0. Reload hands out its registers in turn, so an arm's place in the source decides the
  names in the arms after it. At least twelve orders are exact, so the order is not proof of the original source. The
  twelve seen all have "cursor right" before "cursor left"; the search itself kept "cursor left" and the arm after it
  together, so orders that part them were not tried.

The final C is also 0 under a scratch GCC 3.0 `-O2` with neither extra flag, so the C does not depend on them. Under
2.96 without them it scores 9065.

Failed experiments that would otherwise be repeated:

- `-ffixed-ip` alone or `-ffixed-lr` alone: 9065, the same as neither.
- Changing the character local's type (u8, u16, s16, s32, u32), an inline helper for the table lookup, or a local for
  the row pointer, with `-freorder-blocks` only: none better.
- The same two flags on two other functions of the game, exact under 3.0 and 140 and 45 under 2.96: no change. Nor did
  any single `-ffixed-REG`, `-fcall-used-REG` or `-fcall-saved-REG`. Their gap is a scheduling tie between two argument
  moves before a call at the end of an arm, not register preference.
- The ROM's second copy of this function, 0x80000 higher: the same C scores 1. Its jump table still holds the first
  copy's addresses, which no C linked at the copy's own address can produce.

What is controlled evidence and what is one function:

One function is exact. The preference difference was read from both compilers' dumps of this function, not shown on a
reduced case. Try the pair of flags when 2.96 puts a struct base in `ip` and the target never does; it is not a
profile for the whole game.
