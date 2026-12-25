---
title: in an agbcc game, the m4a sound library's C can need old_agbcc and libgcc or newlib C no interwork, each set per function
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
fix: "Judge a sound-library function under both agbcc and old_agbcc before touching its spelling (register-only rows, or a leaf that pushes `lr`), and one ending `pop {..., pc}` with `-O2` alone; apply an exact trial to that function only."
---

What the function (or case) looked like and the exact compiler and flags:
A GBA game whose own code is `agbcc -mthumb-interwork -O2`. Its m4a library's C sits among hand-written m4a routines, and
libgcc and newlib follow it.

The source change, and the measured result before and after (scores, the judge used):
No source change between the two columns (the app's isolated judge; the first two and `__negdi2` were then applied as
function-only trials in the app).

| function | agbcc -mthumb-interwork -O2 | other profile |
|---|---|---|
| song stop by number (26 instructions) | 25, registers only | old_agbcc: 0 |
| clear the modulation (15, a leaf) | 570, an extra `push {lr}` | old_agbcc: 0 |
| `__negdi2` (11, ends `pop {r4, pc}`) | 210 | agbcc -O2: 0, old_agbcc -O2: 0 |

`-fprologue-bugfix` is not the answer for that leaf: agbcc with it scores 365.

Two source shapes in the same library:
- Player start-up loop: `info = T[i].info; f(info, T[i].track, T[i].n);` folds the table reads into one stepped pointer. The
  target keeps `mov r0, r8; adds r0, #4; adds r0, r7, r0` for the second read. `do { info = T[i].info; } while (0);` gives it
  (4410 -> 0 under either compiler). The `loop` dump shows why the plain form differs: the `+ 4` is hoisted because it is
  the last use of the hoisted table address. decomp-repair rule `loop_table_first_read_fence`.
- Resume: the source's lock (`p->ident++; p->status &= M; p->ident = ID;` under `if (p->ident == ID)`) leaves no instruction,
  but moves the compared word from `r1` to `r3` (10 -> 0 under old_agbcc). Rule `magic_guard_locked_update`.

Failed experiments that would otherwise be repeated:
For the loop: a const or sized table, a local table pointer, a pointer to the element, and reading the member again after the
call, all 4410 or worse. For the resume: locals for the word or the status, volatile fields, an early return, all 10.

What is controlled evidence and what is one function:
Each row is the same C under two profiles. Which compiler the whole library used isn't settled: several of its functions match
under both, so this sets no range. That the original start-up source had a one-shot loop is not known.
