---
title: a branching Thumb leaf that never pushes lr is agbcc with -fprologue-bugfix as well as old_agbcc, and one that never writes r0 returns a word
kind: finding
compiler: agbcc -mthumb-interwork -O2 -fprologue-bugfix
evidence: verified
date: 2026-12-28
fix: "Judge such a leaf under `agbcc ... -fprologue-bugfix` too, not only old_agbcc; when the target copies its parameter out of `r0` and never writes `r0` again, declare it `s32` with no return statement (rule `thumb_leaf_keeps_r0_returns_word`)."
---

What the function (or case) looked like and the exact compiler and flags:
A 20-instruction GBA leaf in a game built with `agbcc -mthumb-interwork -O2`: two halfword fields of its parameter are stepped
and clamped. It has branches, no call and no `push`, and ends `bx lr`. It opens `adds r2, r0, #0` and then uses only `r1`,
`r2` and `r3`, although `r0` looks free.

The source change, and the measured result before and after (scores, the judge used):
The app's isolated judge; the last row was then applied in the app to this function only, and recorded as matched.

| C | agbcc -O2 | with -fprologue-bugfix | old_agbcc -O2 |
|---|---|---|---|
| fields stepped in place (`p->x += 12; if (p->x > 480) p->x = 480;`), `void` | not run | 85 | 85 |
| the same, declared `s32`, no return statement | 215 | 0 | 85 |

Without the flag agbcc adds `push {lr}` and a pop to such a leaf, whatever the C. In a function declared to return a value
that nothing sets, agbcc keeps `r0` out of every value's reach; old_agbcc gives `r0` to the first one, with or without
the return type. So `r0` left alone tells the two compilers apart where both leave `lr` alone.

Failed experiments that would otherwise be repeated:
Under old_agbcc: returning the parameter (an extra `adds r0, r1, #0`), a struct, `s64` or `u8` result, one-field struct
parameters, and static inline helpers all give `r0` to the stepped value. A pointer copy of the parameter with `u32` locals
scores 15 there and goes no further: it is a near miss under the wrong compiler. Keeping that copy with the `s32` result
costs a callee-saved register under agbcc (460); dropping it as well is exact.

What is controlled evidence and what is one function:
The table is one function. Its neighbour, the same shape stepping down, is also exact in the isolated judge under this
profile with an `s32` result. That callers ignore the result is not confirmed: the only caller is not matched yet.
