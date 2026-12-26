---
title: IDO tests the advanced cursor directly in a fixed-stride scan
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-26
---

A nested fixed-stride scan tests zero sentinels in its outer and inner
records. The inherited MIPS II draft scored 640 and omitted both advances.
A saved alternate restored the advances and scored 10 at IDO 7.1
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.
Both remaining rows were the register used by the inner word load and its
branch. The target loaded from a displacement and advanced the base by
the same amount before branching.

Keeping the `do-while` loop, putting the cursor advance in its body and
testing `*cursor != 0` in the condition dropped the staged word local.
The isolated judge scored 0 and the app verified the same source under
MIPS I. Moving the advance before the assignment to the local still
scored 10. Writing the advance inside a pre-test condition or spelling the
inner loop alone as a pre-test `for` scored 615. The exact code also compiled
under a fully typed nested `for` with records of the two measured strides.
Adding `-g3` to the inherited alternate left it at 10.

The existing repair chain scored 216 candidates from the ten-point
alternate without finding the direct test. The new
`do_while_advanced_word_test` rule proposes it when the recorded target
has the matching load, address step and zero test and the temporary has
no surviving uses.
