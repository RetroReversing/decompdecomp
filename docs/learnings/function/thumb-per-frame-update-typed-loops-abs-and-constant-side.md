---
title: thumb per-frame update of 1,092 instructions, typed loops, abs() and the side a constant takes
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

Two large GBA functions whose saved bests were m2c drafts in the tens of thousands, each written once from the target
with a matched neighbour's records (scores from the app's judge).

A 944-instruction menu handler (70740) was exact at the first compile: plain `switch`es with every call written out in
its case (agbcc's cross jumping makes the shared tails), one record array element for each fixed address inside it
(`list[1]`, `list[2].h22`, `list[i + 4]`), `u32`-unit bit-field stores, and `x = A; y = B; o.x = x << 8; o.y = y << 8;`
where the target loads both words before the shifts.

A 1,092-instruction object update (48318) gave 36228 at the first compile and 0 after three edits. Undoing one edit in
the exact source:

- A difference's absolute value compared with a limit: `abs(a.x - b.x) < K`, not the macro's conditional
  (`subs r1, r1, r0; cmp r1, #0; bge; negs r1, r1`, then the limit). The conditional is split over the comparison, the
  limit loaded first, and the registers of the whole function move: 32158 (one of the two tests alone: 25775, 28428).
- `a + 0xF000 - (h << 8)`, not `a - ((h << 8) - 0xF000)`: 9785. Fold moves the constant across the minus sign, so the
  target's `adds r0, r5, r3` (r3 = -0xF000); `subs r0, r4, r0` is the first spelling.
- `(w << 3) + (2 - h)`, not `(w << 3) + 2 - h`: 205. The same fold: the target's `lsls; adds r0, #2; subs r0, r0, r2`
  needs the constant grouped with what is taken away.

decomp-repair `thumb_abs_difference_call` and `thumb_shifted_term_constant_side` (#7908) make all three.
The typed rewrite itself is still by hand (repair requests 1798502655-932c, 1798510651-82ce).
