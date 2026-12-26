---
title: GCC 3.0 on the GBA: a top-bit test spelled as a mask keeps the arm in line; a stored element's address is held before the value is read
kind: function
compiler: GCC 3.0 arm-elf -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: observation
date: 2026-12-26
---

Two functions of a GBA cheat device (gcc-3.0-gba -mthumb -mthumb-interwork -mcpu=arm7tdmi), scored with the app's judge.

**A list page (162 instructions).** A loop over records, `if (flag word's top bit) { switch ...; draw }`.
`if ((s32) value < 0)` moved the whole arm past the epilogue (`blt`), where the target has `cmp; bge` with the arm in line:
GCC 3.0 predicts a signed `< 0` as unlikely. `if (value & 0x80000000)` compiles to the same test and keeps the arm in
line. With the case statements in the target's order: exact at -Os (4675 with the signed test, 0 with the mask), 1730 at
-O2. The app has it saved at -O2 -fno-gcse, found before -Os was tried; -Os needs no extra flag. decomp-repair rule
`arm_sign_test_as_mask`.

**A text editor's key handler (160 instructions).** `pos = G->pos; dst = &G->text[pos];` before the character is read,
and every store of that arm through `dst`, was the shape (8355 -> 780 with the record's offsets right). One arm that
increments `pos` and then reads two members goes through a local copy of the record pointer (-> 250). The case labels
are in code order (the inserting case first). Exact with `-O2 -fno-strength-reduce`, both loops keeping their
subscripts; at -Os the same source scores 2060, so -Os does not explain this one yet.

**Failed, so as not to repeat:** `for`, `while`, `do` and `goto` loop shapes all give the same block order as long as
the test is signed; -freorder-blocks, -fno-thread-jumps and camelot-gcc do not fix it.
