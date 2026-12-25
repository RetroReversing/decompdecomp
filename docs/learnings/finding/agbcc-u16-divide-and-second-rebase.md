---
title: agbcc unsigned shift with a copy is /8 into a u16 parameter, and a second character rebase is two subtractions
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

Two Army Men Advance (GBA) functions under the project's `agbcc -mthumb-interwork -O2`.
(1) A call argument built as `ldrh r2; adds r1, r2, #0; adds r1, #0x10; lsrs r1, r1, #3`.
(2) A text writer whose first range check's `c - 0x30` is reused as `c`, and whose second branch computes
`c - 0x37` as `lsls r0, r2, #0x10; ldr r2, =0xFFC90000; adds r0, r0, r2; lsrs r2, r0, #0x10`.

The source change, and the measured result before and after (scores, the judge used):

(1) `((u32)p[3] + 0x10) >> 3` into a `u32` parameter drops the copy; `(p[3] + 16) / 8` into a `u16` parameter
(first argument `p[2] / 8`) is exact: 555 -> 0 (sub_08019010, the app's judge). With `u32` parameters the division
gives `asrs` (200).
(2) `u16 c; ... c -= 0x30; ... c -= 0x37;` scored 705 (`c = c + 0xFFC9` 675); writing the second as
`c -= 0x30; c -= 7;` is exact (sub_08021E90, 1620 -> 0 with `pal << 12` written at each use).

Failed experiments that would otherwise be repeated:

(1) `(u32)(p[3] + 16) / 8`, `/ 8U`, `(u16)(p[3] + 16) / 8`, `16U`: 505-565.
(2) `c = c - 0x37` inside the store, range checks written as `c >= 'A' && c <= 'x'`, `u32 c`: 705-2080.

What is controlled evidence and what is one function:

Each is one function.
