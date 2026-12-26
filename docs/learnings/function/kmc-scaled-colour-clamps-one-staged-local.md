---
title: Scaled and clamped colour channels are one local that takes the byte first (KMC GCC 2.7.2), 30 -> 0
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 25-instruction N64 leaf (and a second, byte-identical copy of it) under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`: three bytes, each `lbu; mult; mflo; srl 12; sltiu
0x100`, clamped to 0xFF and stored. Only register rows were left: the target loads each byte into `$v1`, the clamped value's
register, ours into `$v0`, the product's.

The source change, and the measured result before and after (scores, the judge used):

m2c's draft has a local a channel and the read inside the product, `a = (u32) (p[0] * k) >> 12;`. The source is one `u32 v` for all
three: `v = p[0]; v = (v * k) >> 12; if (v >= 0x100) { v = 0xFF; } q[0] = v;`. In the app, byte-identical, both copies.

| edit | score |
|---|---|
| staged load, three locals | 30 |
| one shared local, read inside the product | 30 |
| both | 0 |

`v *= k; v >>= 12;` as two statements is 30 again: the product needs its own register.

What would find it next time: decomp-repair rule `scaled_byte_clamps_one_staged_local` (#6246) makes both edits in one child.
