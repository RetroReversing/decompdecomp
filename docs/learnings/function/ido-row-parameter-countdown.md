---
title: Signed row parameter and word countdown in an IDO renderer loop
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 60-instruction HUD function clamps the number of rows it draws at four. For an
input row of at least five, the starting row is the input minus four. Otherwise
it starts at zero and uses the input as the count. Each iteration decrements
the count and increments the row.

The saved draft scored 760 with the two loop updates reversed. Correcting the
directions alone scored 780. Declaring the renderer with its verified signed
byte pointer, two signed word arguments, and two signed halfword arguments,
and keeping a signed word count with a separate row local, scored 370. Using
the original signed halfword parameter as the advancing row brought the score
to 120. In the high arm, assigning four to the count before adjusting the row
produced the exact match. The app recorded a score of zero without a compiler
profile change.

With the matching layout and order, a signed halfword count scored 480. All
scores came from the same target and judge. The type, parameter reuse, and
assignment order controls establish their effects in this function.

The existing parameter-copy elimination also generated a child that scored
455 but could draw extra rows. It deleted the assignment in the low arm and
used the input as the post-join count. The high arm's assignment of four still
appeared in C, but the loop stopped reading it. A prebuilt repair CLI reproduced
this rewrite. Check which definitions reach the loop when applying this family
to a copy inside a branch.
