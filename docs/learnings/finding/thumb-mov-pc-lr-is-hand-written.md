---
title: a Thumb leaf returning with mov pc, lr is hand-written, and dropping -mthumb-interwork only looks closer on it
kind: finding
compiler: agbcc, old_agbcc
evidence: observation
date: 2026-12-24
fix: A Thumb target that returns `mov pc, lr`, or ends `pop {.., pc}` and uses r4-r7 it never set, is hand-written; do not try another compiler profile for it.
---

What the function (or case) looked like and the exact compiler and flags:
A GBA game built with `old_agbcc -mthumb-interwork -O2`. A sweep of every open function's saved best under agbcc and
old_agbcc, -O1 and -O2, with and without `-mthumb-interwork`, showed many large drops without interwork (525 -> 30,
425 -> 230, 215 -> 20). Those functions read r4 or r5 before setting it, keep r0-r3 across their own calls, or return
`mov pc, lr`.

The source change, and the measured result before and after (scores, the judge used):
No source change. The drop is the epilogue: `pop {.., pc}` is one row where the interworking return is three. It says
nothing about the compiler. An empty `void f(void) {}` compiles to `bx lr` under agbcc and old_agbcc at -O1 and -O2
without `-mthumb-interwork`, never `mov pc, lr` (the app's judge, standalone: 300 under all four).

Failed experiments that would otherwise be repeated:
A null-check-and-add leaf returning `mov pc, lr` scored 1250 to 1460 under the four no-interwork profiles.

What is controlled evidence and what is one function:
The empty-function compile is controlled. The hand-written reading is from one game. Runtime functions of the same
game that end `pop {.., pc}` and set every register they read did match without interwork
(agbcc-pop-pc-means-no-interwork).
