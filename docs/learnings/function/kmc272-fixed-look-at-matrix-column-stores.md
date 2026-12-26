---
title: A fixed-point look-at matrix is the published look-at body, stored column by column
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 173-instruction N64 leaf (three `sqrt.s` with the NaN call, four words of zeros, `trunc.w.s` stores) whose saved best stood at
1165 with its axes scrambled; a note on it said the target lacked the square root's NaN branches, which it has. It is the SDK's
look-at with the up vector fixed at (0, 1, 0): `len = -1.0f / sqrtf(..)`, each component `*= len` in place, `right = (zLook, 0,
-xLook)`, up as the cross product, then `m[i][j] = v * 4096.0f + 0.5f` through `s32 (*m)[4]` and the eye `<< 12` in the last row.

Only the order of the stores was left. The app's judge, standalone, on otherwise equal C: columns 0, 2, 1, 3 1375; row by row 190;
columns 0, 1, 2, 3 of the three upper rows and then the last row 0. The order decides which `$f20`..`$f30` each component gets.

`matrix_store_order` offers whole-matrix row and column order, not column order with the last row kept last (on the repair list).
