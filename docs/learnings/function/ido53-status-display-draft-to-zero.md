---
title: A 738-instruction status display from 10075 to 0 under IDO 5.3 -O2, with one empty statement for a block the C++ front end keeps
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A status display (`func_802B7B80`, aero-fighters-assaul, 738 instructions): float bars drawn from vertices, a loop over
four two-word records copied from globals, two lines of text. Filed under IDO 7.1 with a best of
7330; the record copies through `$at` say 5.3. m2c's draft doesn't compile there (a stack word used both as a float and
as a pointer, two pointer/integer compares); with those two fixed by hand it scores 10075.

The hand route (the skill's standalone judge; the app then recorded 0):

| state | score |
|---|---|
| typed records, matrices and prototypes, `for (i = 0; i < 2; i++)` over the four pairs | 2310 |
| literals written out, one local for the bar's lower edge | 1663 |
| if/else arms that each write both values, the object pointer in a local | 774 |
| shared locals for the scaled count and the bar's height | 724 |
| an empty statement after the arm's last inner `if` (`do { } while (0);`) | 400 less, wherever tried |
| the byte global in a local before `formatText(text, format, coins)` | 120 less at the end |
| `if (mode == 0xC) wide = 1; else wide = 0; if (wide)` instead of a ternary in the test | 160 less at the end |
| the bar's height in the dead `max`, set before the edge above it | 0 |

- **An arm's end of its own.** The target reloads the parameter at the end of the `if (flags & 0x800)` arm and the guard's
  `beql` holds the read after the join. IDO 5.3's C front end gives the inner `if`'s end and the arm's end one label. An
  empty statement, a label or a dead assignment between them all bring the second block back; `if (p) { }` and an empty
  `else` do not. Rule `ido_arm_end_own_block` (decomp-repair #5731).
- **That statement stands in for another front end.** The same C without it, through 7.1-ncc's `edgcpfe` and 5.3's
  `uopt`, `ugen` and `as1`, has every instruction right (`ido53-back-end-under-ncc-front-end-large-member-offsets`).
- Which free local carries the byte global matters: 0 for three of eight tried, 10 to 300 for the others.
- Two rows of a float spill at 0x74 against 0x78: the product was set one statement too late (2 -> 0, `statement_slide`).

What the library does alone: from the compiling draft a greedy chain of picked families goes 10075 -> 7560 in 12 steps.
From the exact source with one step undone, `float_local_merge` (206), `reread_temporary_inline` (206) and
`statement_slide` (2) each return to 0. Nothing found the empty statement (400 -> 260), the ternary (160) or an inlined
`38.0f * frac` (16), and the sum recomputed in both arms went 915 -> 760.

Failed experiments, all on the late near miss: variadic and K&R prototypes, casts on the byte argument, line joins,
`arg1 *= 4` (3806), a `u8` prototype (964), float constants as externs (1024 and up).

Controlled: the undone steps above. One function: everything else.
