---
title: The same source compiled as C++ keeps a table address in a saved register that C forms again before each inner loop (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

Symptom: every row right except one address used in two inner loops of a loop. The target forms it once, outside the outer
loop, in a saved register (`lui $v0, %hi(T); addiu $s5, $v0, %lo(T)`, then `lbu $v1, 0xF($s5)`); ours forms it again before each
inner loop in `$a2`/`$a3`, and the saved registers after it are one off. No list class, method or inlined predicate is in sight.

**Try the unchanged source as C++ before any spelling.** The app compiles a candidate as C++ when it is not valid C, so
`extern "C" { }` round the externs, prototypes and the function is enough. In a 712-instruction menu (SN GCC 2.8.1, `-G0 -mips3 -O2
-mgas -meb -mcpu=VR4300 -mhard-float -mfp64`, the app's judge), each row the same text compiled both ways:

| source | as C | as C++ |
| --- | --- | --- |
| first typed rewrite | 3859 | 3179 |
| three loops with the test at the top | 1449 | 779 |
| a ten-byte string copy | 1049 | 379 |
| own counters, one store order | 670 | 0 |

Why, from the `-da` loop dumps of the last row: the outer loop is 154 instructions either way, and the same values are candidates in
the same order. But the address's lifetime is 98 as C and 114 as C++. loop.c (`move_movables`) moves a value when `threshold *
savings * lifetime >= insn_count`, doubles `insn_count` for each value already moved out of an inner loop, and takes 3 off the
threshold for each one moved. The address was the sixth such value: as C it is "not desirable" by a hair, as C++ it moves, and
then moves again out of the loop around it. A lifetime is a distance between instruction numbers, and with equal instruction counts
only the notes between them can differ, so cc1plus must leave more of those (inferred, the notes were not counted).

What does not help: reading the character in place or through a `u8` local, the table as a sized array or in a record,
`-mfp32` (all 670); `*(T + 15)` for `T[15]` (3530); `?:` for the arms (2995, 7700).

decomp-repair's rule `unit_as_cplusplus` (#5640) makes this step where the target has the `lui $v0`/`addiu $sN` pair.
