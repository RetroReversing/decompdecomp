---
title: A path with no return keeps r0 live from entry, so every scratch value goes to r1 (Thumb)
kind: finding
compiler: agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags:

A 103-instruction GBA collision callback, `agbcc -mthumb-interwork -O2`. The target saves the first parameter in r4 at
entry, uses r1 (never r0) for every load and mask before the first call, and ends `bne end; movs r0, #0; end: pop
{r4-r7}; pop {r1}; bx r1`. The draft, `if (..) { arg0 = NULL; } return arg0;`, took r0 for those values and moved r4
back to r0 at the end.

The source change, and the measured result before and after (scores, the judge used):

- `return NULL;` in the arm and no return after it: 230 -> 60, all 14 register rows at once. The exit block uses r0, so
  flow marks r0 live from the first instruction on that path, and local-alloc, which runs before global.c, keeps off it.
- `if ((u8)flags & 0x90)` for a u32 local: 60 -> 0 in the app's judge. It builds the mask, then copies the variable
  (`movs r1, #0x90; adds r0, r3, #0; ands r0, r1`); the plain test masks the constant's register (540).
- decomp-repair rules: `thumb_returned_parameter_falls_off_end`, `thumb_flag_test_byte_cast_mask_first`.

Failed experiments that would otherwise be repeated:

About 50 earlier tries under five profiles kept `return arg0;` and stayed at 245 or 230: declaration order, masks in
locals, the shared `return NULL` label. A result local set at entry (`ret = arg0;`) gives 230 or 430. With the byte cast
in place, `return arg0;` and `return ret;` both give 565. `(flags & 0x80) || (flags & 0x10)` folds to the plain test.

What is controlled evidence and what is one function:

One function, same source with and without each edit. The original really leaves the result unset on that path: its
only dispatcher narrows the callback's result to a byte and returns it, so it gets whatever r0 held (the first argument).
