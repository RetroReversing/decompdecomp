---
title: A 16.16 matrix times a byte or halfword vector is one s64 expression a row (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Two 355-instruction N64 leaves with a 0x88 frame: `lh; lhu; sll 16; or` for each matrix word, `multu` with two `mult` a product, `sltu`
carries, and `srl 16; sll 16; or` before the `sb` (or `sh`). Saved bests 22726 and 35496.

The source change, and the measured result before and after (scores, the judge used):

Written with the integer and fraction halves as two arrays (`s16 i[4][4]; u16 f[4][4];`), a row is
`*out++ = ((s64)M(0,c) * (s64)in[0] + (s64)M(1,c) * (s64)in[1] + (s64)M(2,c) * (s64)in[2] + (s64)M(3,c)) >> 16;`, with
`M(r,c)` as `(m->i[r][c] << 16) | m->f[r][c]` and the last row stored through `*out`. Both 0 at the first compile (`s8` and `s16` vectors), in
the app too.

Failed experiments that would otherwise be repeated:

From earlier agents' notes: the products in `s64` locals first, summed after: 35486; all twelve matrix words in locals: 42384.
Their middle byte was also read as `u8`, which is another program.

What is controlled evidence and what is one function:

Two functions, the same source but for the vector's type.
