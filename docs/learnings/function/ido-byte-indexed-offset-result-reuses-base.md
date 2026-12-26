---
title: IDO byte-indexed offset lookup reuses the base local for the final address
kind: function
compiler: ido-7.1 -O2
evidence: controlled
date: 2026-12-26
families: [indexed_offset_result_reuses_base_local]
---

A ten-instruction N64 offset-table accessor read a base pointer from an object, loaded an unsigned byte index from a cursor, added the indexed offset to the base, stored the computed address, and returned the advanced cursor. The compiler flags were `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

The baseline scored 20 and differed in four register operands. It loaded the base into `$v1` and used `$t1` for the final address. The target held the base in `$a2` and the final address in `$v1`. Its `jr` delay slot stores that final address.

| Source change | Linked score |
|---|---:|
| Read the object base field again as the left operand of the final sum. Keep a separate result local. | 10 |
| Assign the sum to the existing base local before the destination store. | 0 |
| Reverse the sum operands in the same local-reuse candidate. | 5 |

Both the cursor postincrement and `return cursor + 1` forms reached zero with the two allocation changes. The app recorded the exact match under the existing profile. Only one base load was emitted despite the two source reads.

Typed fields, pointer casts, explicit result staging, and moving the pointer increment did not improve the baseline on their own. Adding `-g3` scored 315 because the store moved out of the return delay slot and the register allocation still differed.

These are controlled source comparisons on one function. The measurements show which declarations and expressions changed the emitted registers. The compiler pass responsible for the register assignment remains undetermined. The assembly-gated repair generated the exact-scoring source from the 20 and 10 seeds. [decomp-repair #7426](https://github.com/RetroReversing/decomp-repair/pull/7426)
