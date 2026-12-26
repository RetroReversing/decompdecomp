---
title: the arms of a switch are read by following the target for each case value; a function's own saved C can be fitted too
kind: finding
compiler: gcc-2.7.2-kmc -O2, sn-n64-281 -O2
evidence: controlled
date: 2026-12-26
---

Two message handlers share some arms of their `switch` and not others. Aligned as one body, the arms that differ pull the shared ones
apart. `app/twin_arms.py` follows the target's code once for each value the `switch` can have: only the tests of that value and its jump table
are decided, so each arm comes out whole whatever order it was laid out in and whichever `j` leads into another arm's end.

- An arm at least 80 % the look-alike's keeps its C. The others are written from the target, with their `if`s, and all arms go in the order
  of their first instruction, which is the order GCC lays them out in. In the wrong order one handler stayed at 655; in the right one it is 0.
- A short `default: return 1;` sits among the compares, before every arm. It is written last.
- `v - 1 < 6u` before a `jr` is where a table's switch starts; the same value tested earlier is another `if`.
- A case missing from the saved C leaves the labels after it one off. The table says which: a six-case screen with five arms went from 8015 to
  4060, and hand-made with that arm the merged rules reach 0.

The fit reads only a source and the target, so it also runs on the function's own saved C. In 148 open functions of six N64
games (own saved score up to 5000, under 400 instructions) 79 came closer and 6 exact, 2.6 s each. Of 60 matched functions with a
`switch` treated as open, 11 have a look-alike; the arms took three of those from 1408, 1531 and 3035 to 835, 845 and 1200; no score got worse.

Two globals a look-alike has the other way round are not always exchanged everywhere: `pair(D_A, D_B)`, an inline setter both functions share, keeps
them and only the function's own uses change (970 to 0). Three ways are judged: everywhere, all but the helpers, all but the helpers and what they are passed.
