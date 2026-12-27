---
title: IDO keeps the last shift in the folded timer product register
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 69-instruction N64 state initializer stores the low byte of a table entry in a word member, scales it, then sets up a second value and makes a three-argument call. The target's final shift in the multiply sequence writes back to the existing product register. The recovered `p->timer = (p->timer * 3125) << 4;` introduces a fresh register for that shift and changes 24 allocation rows, scoring 120.

With the same typed declarations and verified call signature, `p->timer *= 50000;` scores 0. The preceding byte mask bounds the scaled result to 12,750,000, so folding the scale preserves the signed arithmetic. Four alternate spellings of the surrounding typed field access and branch compile identically to the 120-point version.

The third and second call operands are scheduled earlier than the first, which is written in the `jal` delay slot. The correct ordered literals and typed field and table accesses were needed before this isolated comparison.
