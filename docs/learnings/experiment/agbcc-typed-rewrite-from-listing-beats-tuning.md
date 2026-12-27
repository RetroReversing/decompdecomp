---
title: On a small agbcc function, a clean typed rewrite from the listing beats tuning the saved best
kind: experiment
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: thirteen open GBA functions of 78 to 233
instructions, `agbcc -mthumb-interwork -O2`, that several agents and every repair family had left at 25 to 2800.

The source change, and the measured result before and after (scores, the judge used): each was written again from its
listing, without looking at the saved C's temporaries: globals as `extern` records and record arrays with `s16`
members, callee prototypes from the callees' matched C, members read again at every use (no cached pointer or value),
early `if`s and `switch` arms in the listing's order. All thirteen reached 0 in the standalone judge, five of them on
the first compile (from 440, 1880, 2195, 2280 and 2340) and one on the first grid (2150). The rows that saved bests
blamed on register allocation were not:

- a cached state byte (`s = p[2]`, `p[2] = s | 0xFF`): the member's own `|= 0xFF` and `++` share the first load by
  themselves and give `ldrb r3; adds r0, r3, #0; cmp r0` (25 -> 0);
- two registers that both hold zero in a run of stores: one store stood on the wrong side of another
  (`rec.a = 0;` belongs after `lim = 0x10;`), and with the listing's order plain `= 0` gives both (440 -> 0);
- a parameter held in two registers (`mov r8, r0; mov r7, r8`): plain `s16` parameters used in both arms of an `if`
  make that copy; adding a local for it moves away from the target (650 -> 0, 2800 -> 0).

Smaller steps that were needed after the rewrite, now rules in decomp-repair (#7740):
- `f() & 3` whose target keeps `lsls r0, #16` before the `ands`: `(u16)f() % 4`.
- `p->m = (f() & 0xF) * 3 + K;` with the mask loaded before `p`: `s16 r = f() & 0xF;` first.
- `x - (flag * 0x10 - 0x10)` folded to `x + 0x10 - ...`: cast the subtracted part to `s16`.

How the compiler is driven: the preprocessed file goes to the pinned `agbcc` directly and its assembly is compared with
the target listing after both are normalised (labels, pool words, `ldsh`/`ldrsh`). Hundreds of variants take seconds; the
judge confirms only the last one.

Failed experiments that would otherwise be repeated: `prove_chain.py --families all --combine 10` and `fence_solver.py`
on the saved
bests of 25 and 2800 (no gain, by the notes left on them).

What is controlled evidence and what is one function: the three rules were each undone and recovered. That the rewrite
works better than tuning is thirteen functions of one game.
