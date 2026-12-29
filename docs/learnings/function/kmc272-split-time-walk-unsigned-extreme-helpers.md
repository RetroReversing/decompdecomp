---
title: Unsigned maximum and minimum through helpers that keep their parameter, in a walk over a list of split times
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 175-instruction N64 function that estimates each
unfinished racer's time from a linked list of split times (top-gear-rally-2 `func_800B5FAC_code_800AD420`), under the
profile above. The saved best, 4595, stepped byte offsets by hand over single externs, held the count's address in a pointer,
wrote the float to unsigned conversion out with its top bit in a local, and left an endless loop by a `break`.

The source change, and the measured result before and after (scores, the judge used; the app's judge throughout): written once
from the target with record arrays, `for` loops, `while (a != 0 || b != 0)` and `(u32)` conversions, the first compile was
1750 and only the second inner loop differed. There the target copies each extreme to a register, tests, and copies it back
(`addu $v1, $a3, $zero; sltu $v0, $a0, $v1; beql $v0, $zero; addu $v1, $a0, $zero; addu $a3, $v1, $zero`). That copy is
an inline function's parameter, and the spelling inside it decides the test:

| Helper for the larger value | Score |
| --- | --- |
| none, `max = (max > d) ? max : d;` | 1750 |
| `return (a > b) ? a : b;` | 410 (`bnel`, operands the other way round) |
| `if (a > b) { return a; } return b;` | 565 |
| `return (b >= a) ? b : a;` | 855 |
| `if (a <= b) { return b; } return a;` | 1370 |
| `if (a <= b) { a = b; } return a;` | 0 |

From the draft, with decomp-repair #8115 and #8116's rules: conversion 4190, `while` 4190, helpers 3602, then by hand the
offsets as record arrays and the count with its neighbours as one record 665, the last offset as `i * 2` 525, and the early
`if (count == 0) { return; }` dropped, since it repeats the loop's own entry test, 0.

Failed experiments that would otherwise be repeated: writing the 2^32 double and the 2^31 bit as globals or locals (5835 to
9717 by earlier agents): both are the compiler's own, from the unsigned conversions. Reading the count as a plain extern with no
record made the draft worse (3602 -> 4665). In the exact source the endless loop with a `break` instead of the `while`
costs 2122, though in the draft the same edit changes nothing.

What is controlled evidence and what is one function: the table is one function's second loop, each row one compile with the
rest of the source exact. No separate snippet was built.
