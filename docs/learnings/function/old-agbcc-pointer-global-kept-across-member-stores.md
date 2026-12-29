---
title: Record member stores keep a pointer global in its register; byte pointer stores reload it (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

What the function looked like: a 280-instruction GBA thumb sound-effect starter. It reads one pointer global at a fixed
work-RAM address about ten times. At the end it fills two records (`strb`, `strh`, `str` through a table element) and
the target then uses the global from the register it already had. The saved best (m2c's `*(u8 **)0x..` reads, two locals
holding that address, `rec[4] = v;` and `*(u16 *)(ent + 8) = v;` stores) loaded it again after the stores: a second
`ldr r3, [r3]` and about 40 register rows from there on.

The source change and the measured result (isolated app judge, then recorded as a match by the app):

- Saved best: 1145 under the function's `agbcc -mthumb-interwork -O2`, 1085 under `old_agbcc` with the same flags.
- A fresh rewrite with typed records and `extern Synth *D_X;` read directly at every use: 990 under agbcc, 75 under
  old_agbcc at the first compile.
- Last row group: `(i << 16) | G->count | (r << 24)` evaluates the shift first; `G->count | (i << 16) | (r << 24)`, 75 -> 0.

From the saved best the same match is: the global as `extern u8 *D_X;` alone 1135 (worse); with the stores as record
members and the staged table store as one element store 45; without the store at offset 0 (`*(u8 **)ent = v;`) 1105, so
one byte pointer store left is enough to lose it. decomp-repair rule `thumb_pointer_global_kept_across_member_stores`
(PR 7901) makes that child, and `copy_back_set` with `arm_byte_pointer_sum_offset_first` takes it to 0.

Failed experiments that would otherwise be repeated: about forty register and declaration-order variants of the saved
best under agbcc by earlier agents (none below 1145), and `prove_chain` with every family from the saved best under
old_agbcc without the rule (900 after 1500 variants).

What is controlled and what is not: the scores of each edit alone and together are controlled, on one function. That GCC
treats a structure member store as unable to change a scalar at a fixed address is the likely reason, not checked in the
compiler's source here.
