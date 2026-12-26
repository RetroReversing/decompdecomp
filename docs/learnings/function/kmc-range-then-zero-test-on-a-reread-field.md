---
title: A byte tested in a range and then against zero, on two branches, was read from its field in each test (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

## Symptom

A 67-instruction N64 position setter, best 655. The target tests a mode byte with two branches, the range first
(`addiu $v0, $a0, -1; sltiu $v0, $v0, 2; bnez`, then `bnez $a0`); ours tests zero first, and two registers are swapped after it.

## Source change and measured result

```c
t = p->mode;                                   /* 655 */
if ((t == 0) || ((u32)(t - 1) < 2U)) {
if (p->mode == 1 || p->mode == 2 || p->mode == 0) {   /* 0 */
```

| edit | score |
| --- | --- |
| the order alone, still through the local | 755 |
| the field read in each test, the old order | 655 |
| both (`((u32)(p->mode - 1) < 2U) \|\| (p->mode == 0)` too) | 0 |
| a `switch` with cases 0, 1 and 2 | 700 to 1050 |

## Why (read from the instructions; the pass was not dumped)

On a local both operands are simple, and GCC joins the comparisons into one value (`sltiu`; `sltiu`; `or`): that is the 755.
Two member reads stay two branches, and cse makes them one load again.

## Automation

decomp-repair #6516, rule `range_then_zero_test_field_reread`: 655 -> 0 in one step.
