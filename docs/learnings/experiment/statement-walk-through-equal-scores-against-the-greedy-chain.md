---
title: a walk that moves one statement at a time through equal scores finds no more than the greedy chain of order families for the same compiles
kind: experiment
compiler: gcc-2.7.2-kmc, sn-n64-281, ido-5.3 and ido-7.1, each function's own flags
evidence: observation
date: 2026-12-25
---

Three near-misses whose recorded fix was a series of statement moves, some scoring the same as the C before them, suggested a
search the app doesn't have: move any one statement past the ones it commutes with (member paths and globals compared, static
inline helpers included), and accept equal scores. Tried on open functions of N64 games, read only, with the same cap of judged
children for each arm. "Greedy" is the greedy chain over the library's order families; "half" spends half the cap on greedy, then
walks from its best.

| functions | cap | greedy: improved, exact | walk alone | half and half |
|---|---|---|---|---|
| 38 drawn at random among those with a valid move | 40 | 22, 1 | 9, 0 | not run |
| 48 with 30 or more moves | 150 | 37, 0 | 25, 0 | 35, 0 |
| 56 with 30 or more moves, opcodes differing by at most 4 | 150 | 34, 2 | 27, 2 | 38, 4 |
| 57 others with 60 or more moves, the same opcodes | 150 | 38, 9 | not run | 39, 8 |

The third row looked like a niche, so the fourth was drawn afterwards to test it: 7,716 compiles against 7,651, half and half
lower on 11 functions and higher on 7, one exact match fewer. That is no gain worth a second search, so it was not built. On the
three functions that suggested it, 500 compiles from the C before the fix matched none of them.

What was not separated: greedy and walk were run once each, and the first three rows chose the gate the fourth tests.

Splitting copies first does not change this. An N64 function (sn-n64-281) had gone from 255 to 0 by writing each component copy
`o->a.x = T[i].x;` as a load and a store of its own before the walk. Of 55,750 open functions saved at 600 or less, 61 have three or more
copies from memory to memory in a run. On the 25 closest built with GCC, with every copy split and 150 compiles each: 5 splits did not
compile; on the other 20 the split alone was never better than the saved C, the walk got below the saved score on 2 (400 -> 315,
420 -> 360), and none became exact. Not compared: a greedy chain on the same 20.
