---
title: old_agbcc: a member loaded through r0 into r1 for a test, then a call, means the pointer is the call's argument
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 141-instruction GBA sound command in a project whose default is `agbcc -mthumb-interwork -O2`. The saved best was 80
there and 40 under old_agbcc, register rows only, and dozens of tries by several agents went on declarations and
temporaries. It was one missing argument.

**The sign.** `ldrb r1, [r0, #0x0B]; cmp r1, #1; bne ..; bl f`, where ours has `ldrb r0, [r0, #0x0B]; cmp r0, #1`. The
member avoids its own base's register because the base is still needed: it is in `r0` for the `bl`. m2c wrote `f()`, since
nothing sets `r0` just before the call. The callee's matched C takes a pointer, and `signatures.py` said so
(`[missing-argument]`) as soon as the session started.

| C | old_agbcc | agbcc |
|---|---|---|
| saved best, `f();` | 40 | 80 |
| saved best, `f(q);` | 0 | 170 |

The rows it moved were not only at the call: the registers of three later constants (`movs r2, #1`, `mov r3, ip`,
`movs r6, #2`) changed with it. Under the project's default compiler the right argument scores worse, so a search there
drops it. Make every `[missing-argument]` edit first, and judge it under both compilers.
decomp-repair rule `thumb_tested_member_base_still_in_r0_argument` (#7890) makes the edit: 40 -> 0, one child.

**A plain typed rewrite gets there too**, using the next function's records: 835 at the first compile, then 330 (a
`(Hit *)` cast at offset 6, where a struct member is aligned to 8), 115 (the offset table in a local), 5 and 0. Undoing
one thing from it (isolated judge):

| change | old_agbcc | agbcc |
|---|---|---|
| none | 0 | 530 |
| the element after the join held in a pointer, `h = &e[i]` | 5 | 535 |
| the call without its argument | 40 | 315 |
| the offset table's address written inline | 220 | 940 |
| `*(Sound **)0x03005F78` in place of the symbol | 375 | 765 |
| `D->arr[n - 4]` written twice, not through one pointer | 1260 | 1585 |

One function; each row of the tables is one change alone. The register reason is read from the listing, not from
old_agbcc's allocation dump.
