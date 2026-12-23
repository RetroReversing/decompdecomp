---
title: A u16 state test written as equalities keeps the andi that m2c's range test drops
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: controlled
date: 2026-12-23
---

What the function (or case) looked like and the exact compiler and flags:

A 136-instruction N64 function opens with a test of a `u16` global for three states. The target has
`andi $v1, $v1, 0xffff` before the third compare. m2c writes the test
`((u32) (state - 1) < 2U) || ((state & 0xFFFF) == 3)`.

The source change, and the measured result before and after (scores, the judge used):

`(state == 1 || state == 2) || ((state & 0xFFFF) == 3)` keeps the `andi`: the app's standalone judge went from 100
to 0 with no other change. The library family `range_test_equality_pair` writes this child.

Failed experiments that would otherwise be repeated:

None.

What is controlled evidence and what is one function:

The one-line change and its effect are controlled (same source otherwise). One function.
