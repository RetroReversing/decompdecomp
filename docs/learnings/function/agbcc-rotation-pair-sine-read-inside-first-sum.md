---
title: A point rotated twice: the table reads inside the first sum
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 163-instruction GBA limb placer (agbcc -mthumb-interwork -O2) that turns two points by one angle. The target multiplies
`x` by the cosine (`mov r3, r8; muls r3, r4`) before it loads `y` and the sine (`ldrsh`), and both sums land in `r3`.

The source change, app judge 1895 -> 0. Four edits to the saved best, none enough alone (isolated judge):

- the loads and table reads inside the first sum, `sum = p->x * (c = TABLE[a + 0x40]) + p->y * (s = TABLE[a]);`, with
  `x = p->x; y = p->y;` after it for the difference: alone 4020; everything but this 1310;
- the products not staged, `dif = c * y - x * s;` for `p1 = ..; p2 = ..; dif = p1 - p2;`: alone 3275, all but this 3770;
- one `sum`/`dif` pair for both rotations: alone 1155, all but this 3115;
- the element pointer set in one statement: alone 1910, all but this 1415.

A fresh typed rewrite (three records, `if` for the smaller of two heights) scored 1310 at its second compile, and the
first edit took it to 0. decomp-repair rule `thumb_rotation_pair_shared_accumulators` does all four in one child (1895 -> 0).

Failed: `rx = c * x; y = ..; s = ..; rx += y * s;` gives the right instructions in other registers (180); a second pair of
sums for the second rotation 3490; a `?:` for the smaller height keeps an extra copy.

One function. That the assignments inside the sum matter for the order of the loads is measured, not traced in the compiler.
