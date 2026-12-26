---
title: an offset packed in two halfwords is summed in the local that then takes the call result (KMC GCC 2.7.2, 15 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 77-instruction N64 relocator walks records with a `switch` and calls `r = load(p, p->base + ((hi << 16) + lo));`. The target has
`sll $v0, $v0, 16; addu $v1, $v0, $v1; jal; addu $a1, $a1, $v1` and the call's result in `$v1` after it. The saved best, one expression, had
the low halfword in `$a1` and the base in `$v1` (three register rows, 15).

Source change: `r = (hi << 16) + lo; r = load(p, p->base + r);`. 15 -> 0, judged by the app.

| spelling | score |
| :-- | --: |
| one expression, `(lo + (hi << 16)) + base` | 15 |
| the offset in a local of its own | 15 |
| `base + ((hi << 16) + lo)` | 30 |
| `r = hi << 16; r += lo;` then the call | 35 |
| `r = offset; r += base; r = load(p, r);` | 5 |
| `r = offset; r = load(p, base + r);` | 0 |

The sign to read is the register: the sum is formed in the one the call's result is kept in. decomp-repair rule
`call_result_local_stages_packed_offset` (#6262) makes the edit.
