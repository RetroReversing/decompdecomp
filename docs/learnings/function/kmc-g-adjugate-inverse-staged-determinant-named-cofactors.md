---
title: A 3x3 inverse under KMC -g is exact with the determinant accumulated over statements and each cofactor named
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 134-instruction N64 float leaf that writes the inverse of a 3x3 `f32` matrix and returns the output, under
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` (its neighbours' profile). The target reads through `$a1` before
`addiu $sp` and interleaves the FPR saves with the body.

The source change, and the measured result before and after (scores, the judge used):

Isolated judge, one change at a time from m2c temporaries folded into `m[k]` (the saved best was 5620):

| source | score |
|---|---|
| fields in input locals, plain `f32 *m` | 1645 |
| the same, `const` parameter (loads pass the register saves) | 780 |
| direct `m[k]` reads, `const` | 900 |
| each store split, `t0 = cofactor; out[0] = t0 * det;` | 200 |
| determinant accumulated over four statements (`det = a - b - c; det += d; det += e; det = det - f;`) | 55 |
| and divided into a second local, `inv = 1.0f / det;` | 0 |

The last two are the app's judge too (byte-identical, linked). Under `-g` the statement boundaries are line labels,
which decide where the assembler puts a `nop` before `mul.s`. decomp-repair rule
`float_adjugate_inverse_debug_statements` (decomp-repair #5274) writes the split form; `const_pointer_parameter` does
the parameter.

Failed experiments that would otherwise be repeated:

- Without `-g`: 2260 at best, the `nop`s before `mul.s` are missing.
- Shared two-factor products in locals (`ae`, `bd`, ...): about 6500.
- All nine cofactors in locals before the first store: about 9000.
- Joining or splitting the other lines of the compact form (greedy over every boundary): no gain.

What is controlled evidence and what is one function:

One function; each row is one judge.
