---
title: Three typed rewrites: a Gauss-Jordan inverse, a scissor/state list builder, a clipped text drawer (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Three functions of one N64 game, SN GCC 2.8.1, all matched in the app from typed C written from the assembly; the
saved drafts (7147 to 11946) were not the starting point.

The source change, and the measured result before and after (isolated byte judge; the app's match confirms each 0):

| Function | Start | What decided it | Score |
|---|---|---|---|
| 4x4 matrix inverse, 232 instructions (flags above with `-mfp32`) | 7875, first typed C | matrix parameters as a record holding `f32 m[4][4]` (`in->m[i][j]`), not `f32 in[4][4]` | 3815 -> 905 |
| the same | | a `static inline` absolute value with two returns; the pivot kept in the variable it is divided by | 905 -> 365 |
| the same | | the row index set before the second absolute value; the output loop's row in the elimination loop's row variable | -> 5 |
| the same | | in the pivot arm: the plain value, the index, then `if (!(big >= 0.0f)) big = -big;` | 5 -> 0 |
| scissor and state list, 175 | first compile | gbi-style macros on `gfxDlCursor++`, `gDPSetScissor` with float conversions, one global read into a local before the packets | 0 |
| clipped text drawer, 204 (`-mfp32`) | 14777, adapted from a matched sibling | sibling's inline helpers; four colours through a macro that loads the alpha each time | -> 60 |
| the same | | `(colour & 0xFFFFFF) \| (alpha << 24)`, the RGB half first | 60 -> 30 |
| the same | | the call's result local reused for the alpha test, built as `r = a; r \|= b;` | 20 -> 0 |

Float literals (`1.0f`) link and match the pool reads here.

Failed experiments that would otherwise be repeated:

- Alpha test in one expression, in either order, through `u8` locals or an inline helper: 20 every time.
- Inverse: a flat `f32 *` parameter indexed `i * 4 + j` is not the record form (3945).

What is controlled evidence and what is one function:

Each row is one function. As rules in decomp-repair (#8335): `matrix_param_record_member`,
`abs_arm_value_then_negate`, `call_result_reused_for_or_test`.
