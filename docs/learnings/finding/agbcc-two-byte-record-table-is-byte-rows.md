---
title: A table of two-byte entries indexed by lsls #1 is u8 T[][2], not an array of records (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function looked like: a 622-instruction GBA room drawing function written from its listing with typed records,
exact but for one row. The target tests the first byte of a two-byte entry, `lsls r1, r5, #1; adds r1, r1, r6; ldrb r1,
[r1]`; ours had `lsls r1, r5, #2`.

The source change: `typedef struct { u8 b0; u8 b1; } Item; extern Item T[];` with `T[i].b0` became `extern u8 T[][2];`
with `T[i][0]`. A plain struct's size is rounded up to four bytes here, so an array of two-byte records steps by 4.
Measured with the app's judge: 150 -> 0. The step is decomp-repair's rule `arm_two_byte_record_table_as_rows`.

The same function and a 476-instruction one of the same game were otherwise exact at their first compile, from drafts at
24,950 and 14,555: written once with the matched neighbours' records, `for` loops with `u8` counters, `break`,
`objs[i].x` at each use and `abs()`.

What is controlled evidence and what is one function: the change of size is the only edit between the two scores, on one
function; the compiler's source was not read for it.
