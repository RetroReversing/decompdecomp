---
title: "GCC 2.96 stand-in for 3.0: a returned constant between a stored constant and its store is one result local (GBA)"
kind: finding
compiler: camelot-gcc (GCC 2.96) -O1 with -O2's passes, -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 226-instruction Thumb menu page (a `switch` on the
cursor, key tests, nested message boxes) in a game built by GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md). Two arms end
`movs r3, #0; movs r0, #3; str r3, [r2, #0x54]`, the returned constant between the stored one and its store. Typed C with
`p->state = 0; return 3;` was exact under a scratch GCC 3.0 `-O2` at the first compile. Under 2.96 the store came before
`movs r0`.

The source change, and the measured result before and after (scores, the judge used): the isolated judge; the app recorded 0
for the function and its copy at another address. "O2 at O1" is the flag list of gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md.

| C | profile | score |
| --- | --- | --- |
| `p->state = 0; return 3;` | -O2 -freorder-blocks | 520 (`return 2` moved above its compare) |
| the same | O2 at O1 | 120 |
| `r = 3; p->state = 0; goto out;`, every exit through one `out: return r;` | O2 at O1 | 0 |

Every assignment is read and the program is the same. decomp-repair rule `thumb_constant_result_set_before_last_store` (#5798)
makes the edit.

Failed experiments that would otherwise be repeated (O2 at O1):

- `r = 3; p->state = 0; return r;` in the arm, without the shared exit: 120.
- the shared exit with the result set after the store: 120.
- fewer passes: `-O1 -freorder-blocks` 9480, with `-fschedule-insns2` 8510, with `-fgcse` and both schedulers 14380.

What is controlled evidence and what is one function: one edit on one function and its copy. That the scheduler breaks the tie by
instruction order is a hypothesis; the dumps were not read.
