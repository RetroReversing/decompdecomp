---
title: A text menu's last row setter loads the font first only behind a loop note
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 698-instruction N64 pause menu draws six text rows, each a colour setter and a draw call:
`setStyle(FONT, c[k][0], c[k][1], c[k][2], 0, 0, 0); drawString(..)`. The last row's setter takes three `u8` locals in
place of the zeros. In every row the target loads the font global into `$a0` first (`lui $a0; lw $a0; lbu $a1`). In
the last row a plain source loads it only after the first local (`lbu $v0, 0x3f($sp)`).

An empty `do { } while (0);` in front of that last setter: 120 -> 0 (fast_judge, then the app's judge). The insn after a
loop note is a scheduling barrier, so `rank_for_schedule` can't put the independent `$a0` load after a stack store.
Library rule: `menu_last_row_style_fence` (RetroReversing/decomp-repair#8299).

Did not help:

- the setter/draw pair as a `do { .. } while (0)` macro on every row: 606, and 175 with the locals cleared by a chained
  assignment. The weighted references then swap `$s0` and `$s1`. Any other set of rows wrapped is 145 or worse;
- other prototypes for the setter, static inline setter or draw helpers, other types and orders for the three locals.

Two earlier steps on the same function: a store to one member of an array element placed before scalar global reads
(`*(s32 *) ((u8 *) slots + i * STRIDE + 8) = 0;`) must not be a record member, or the reads move above it (160 -> 120);
and a value reused from the switch must be its own local (205 -> 160).

One function; the barrier itself is documented for other functions too.
