---
title: IDO -O2, two swc1 of different float constants exchanged in a constructor (20) is the class's field order with literal constants, under ido-7.1-ncc (20 -> 0)
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [ido_constructor_float_constants_grouped, ido_float_literal_mul_comma_rhs]
---

## Case

A 74-instruction N64 sprite constructor (allocate when NULL, base constructor, then about 20 constant field stores and three `K * 255.0f`
colour channels). The saved C held `1.0f`, `255.0f`, `12.0f` and `0.5f` in locals and had its stores in an order a search had found. Two rows
were left: `swc1` of the 12 and `swc1` of the 1 in each other's place (20).

## Source change and scores (exact judge, isolated; the app recorded 0)

Written once as C++ from the target, a typed record with inline setters (`scale(x, y, z)`, `color(r, g, b)`) and every constant a literal, it was 0 at the
first compile under ido-7.1-ncc. Neither the class nor the setters matter: `scale` and `color` can each be written out. Reduced to edits of the saved C:

1. the 12s together after the plain halfword stores, the three 1s together after the later ones, the three channels side by side: 1275 alone;
2. the four locals as literals, the factor `(0, 255.0f)`: 20 alone under ncc, 35 under ido-7.1;
3. both: 0 under ncc, 15 under ido-7.1 (three `mul.s` with their operands the other way round, `ido71-ncc-float-mul-source-order.md`).

A plain `255.0f` in the exact source is folded: 1695.

The three equal stores depend on how they are spelled: member stores `sx, sy, sz` and the cast stores `0x4C, 0x48, 0x44` both give the target's
`0x4C, 0x48, 0x44`; the cast stores in ascending order, and the members in descending order, 20.

## Failed experiments

- One-statement moves of the saved C with its locals (485 orders): none below the start. All four literal locals must go; any one kept is 45 or 1090.
- Under ido-7.1, the exact text with the factors swapped or `(0, x)` on either or both factors: 10 to 15.

## Scope

One function. The scores of the pieces are controlled (one edit each). Why uopt numbers the constants differently for locals is not known: IDO has no
public source.
