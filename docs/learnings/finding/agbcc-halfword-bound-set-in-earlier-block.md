---
title: agbcc: a small negative bound loaded as 0x0000FFF6 and shifted up was an s16 local set in an earlier block
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A GBA (Thumb) menu step compares a signed halfword with -10. The target shifts both sides up and compares:
`lsls r1, #0x10; ldr r0, =0x0000FFF6; lsls r0, #0x10; cmp r1, r0; bge`. The plain `if (p->v < -10)` gives
`lsls; asrs; movs r1, #10; rsbs r1, r1, #0; cmp`.

Fix (judge verdict: 1290 -> 10 on a typed rewrite): `s16 low;`, `low = -10;` among the function's first statements, and
`if (p->v < low)`. The later step to 0 was another place.

Why, from the pass dumps: the C front end compares in halfwords, so -10 is a halfword register that is then sign
extended (`ashift`, `ashiftrt`) beside the value's own extension. With the constant set in the same block, combine
folds it into its two shifts and only a word -10 is left. Set in another block it has no link to that set, so both
operands of the compare are still `ashiftrt` by 16 and combine drops the pair; the halfword constant is then loaded
from the pool just before its `lsls`.

Same code as the plain test, so no help: the local set right before the `if` or right before the sum, `-10 > p->v`,
casts of either side, a `u16` member with a cast (1290 each). `(p->v << 16) < (-10 << 16)` loads the shifted word
0xFFF60000 (650, not the target's two instructions). `<= -11` and `p->v + 10 < 0` are worse.

decomp-repair rule `thumb_negative_halfword_bound_head_local` makes this child.

Also in that function and a sibling: `a + K - b` in one expression lets GCC's fold move K onto `b`; `K - b + a` keeps
the add on the loaded `a` (235 -> 0, rule `thumb_constant_on_first_sum_term`).
