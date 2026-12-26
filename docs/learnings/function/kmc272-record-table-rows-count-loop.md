---
title: A level block loader over a table of 0x14-byte records
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 85-instruction loader; m2c sees three members of one record table as three unknown words. A hand rewrite without the
record type scored 3668.

- Typed as `Rec T[]` with `T[level].count`, `for` loops, the level global read again at each use: 2115 at the first compile.
- The inner loop walks an entry pointer with its count in a local set before the store that follows them: 45.
- The last nine rows exchanged the two saved registers. Their allocation priorities are equal (11 refs, 55 live), so the
  lower pseudo wins: `s32 total = 0;` declared before the counter, 0.
- Cast rows, `((s32 (*)[5]) &D)[r][0]`, keep the symbol's address in a register (3233); only a declaration as an array of
  rows gives `lui; addu; lw %lo(D)` at every read (938 on the same C).

decomp-repair rules `m2c_unknown_word_table_long_rows` and `m2c_table_count_reread_index_do_while_for` take m2c's draft
4617 -> 1905 -> 938, and three older families to 0; without them the search stopped at 348.
