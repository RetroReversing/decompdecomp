---
title: Loop exit test inside the body keeps the top test and hoists a global's %hi (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 52-instruction search in an N64 game: an outer loop over 15 entries from a getter, an inner loop over a record table,
two-byte comparisons written by the target as a value of `&&` (`v = 0; if (a) v = b;`). The recorded KMC 2.7.2 profile
cannot make its `lui $v0; addiu $s1, $v0, %lo(table)` split address, so the profile was wrong: under KMC the best was
1183, under SN 2.8.1 the same source was exact.

Source shape that matched: `static __inline__` predicates for the two byte-pair tests, a record pointer
`p = &table[j]` in the inner body, and both loops with the exit test around the body
(`for (i = 0; ; i++) { if (i < 15) { ... } else break; }`, or `while (1)` with the step inside the `if`).

Measured with the judge, from typed records: plain nested `for` loops 2013; predicates without the record pointer 1320;
both loops with the test in the body 110, then `return K` inside the loop written as `break` 0. Without the predicates
the test-in-body loops scored 3259. `if (i >= N) break;` at the head and `if (...) { ...; i++; continue; } break;` do
not give the same code (2013 and 1569).

decomp-repair rule `counted_for_test_as_if_else` with `return_as_break` does the last two steps. One function.
