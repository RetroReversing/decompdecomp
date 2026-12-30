---
title: GBA saved bests far off under agbcc -O2 can be close or exact under old_agbcc -O1
kind: finding
compiler: old_agbcc -mthumb-interwork -O1
evidence: observation
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags: a game set to `agbcc -mthumb-interwork -O2`,
258 open functions with saved bests scoring 1 to 1200, each judged unchanged under `old_agbcc -mthumb-interwork -O1`
and under `agbcc -mthumb-interwork -O1`.

The source change, and the measured result before and after (scores, the judge used): no source change. Under
old_agbcc -O1: 965 to 250, 560 to 105, 500 to 65, 510 to 60 (four functions), 1155 to 520, 1080 to 395. 14 functions
were matched this way by hand in one session. The app's profile probe now judges the other agbcc build at the
function's own level and at -O1 whatever the score (consoles/gba/profile_probes.py).

Failed experiments that would otherwise be repeated: agbcc -O1 left most of those bests at their original score, so
the level alone is not the difference. A score far from exact under agbcc says nothing about which build it was.

What is controlled evidence and what is one function: the scores are one game's, reported by the matching session.
`tests/test_gba.py` checks the mechanism on the demo (the reverse direction: set to old_agbcc -O1, built by agbcc -O2).
