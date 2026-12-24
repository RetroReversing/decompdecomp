---
title: A constant colour fill built from channel locals keeps its andi/sll/or chain
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 126-instruction N64 leaf that copies a palette and fills two more palette rows: two loops of 8 halfwords inside an
outer loop of 2. SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64. The first inner
loop stores 0xFFFF; the second stores a value the target builds before the loop with `andi rX, 0xF800; ori 0x7C0;
sll rB, 1; or; ori 1`, `rX` holding -0x800 loaded before the outer loop and `rB` holding 0x1F. The value is also
0xFFFF, so a search had written the literal in both loops (score 1040).

What matched (0), judged by the app's judge:

- `red = 0x1F << 11;` (an `s32`) set between the two inner loops, `blue = 0x1F` in the first loop's `for` init, and the
  store written `(red & 0xF800) | 0x7C0 | (blue << 1) | 1`.
- The outer loop written `while (1) { if (i >= 2) break; ... i++; }`: the target tests at the top and jumps back.
- The palette copy loop with a counter of its own, not the outer loop's.

Controls, each the matched source with one change:

- `blue = 0x1F;` as a statement before the first `for`: 60.
- One counter shared by the copy loop and the outer loop: 170.
- `(0x1F << 11)` written in the expression, no `red` local: 495.
- `while (i < 2)`, `for (i = 0; i < 2; )` or `for (;; i++)` with the test inside: 1125.

A misread cost time: two pages of `get_assembly` joined by hand repeated an `addiu` of the loop counter, and the
search chased a second increment that the target does not have. Check page boundaries before reading a repeated row.

One function: the reading (channel locals of a packed-colour macro) is an interpretation, not shown in another game.
