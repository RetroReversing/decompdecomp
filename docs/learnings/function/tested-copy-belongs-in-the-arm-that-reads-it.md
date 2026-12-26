---
title: A tested copy that only one arm reads belongs in that arm (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

A 46-instruction N64 table initialiser (`-G0 -mips3 -mgp32 -mfp32 -O2`). A stored count is tested for zero, and otherwise
clamped to a limit. The target loads it, branches and copies it in the slot: `lw $v0; bnez $v0; move $v1, $v0`. Ours
loaded straight into `$v1` and left a `nop` in the slot.

m2c wrote the copy above the test and tested the copy: `v = t; if (v == 0) { .. } else { .. v .. }`. The two locals then
join into one register. Written `if (t == 0) { .. } else { v = t; .. v .. }` it is exact (210 -> 0 in the app's judge).
Reading the field again in both places, with no `t`, is exact too: cse turns the second load into the copy.

Failed (isolated judge): testing `t` with the copy left above, 210; the clamp as `?:` with the test turned round, 380 or
215 (other `?:` forms are 0). Earlier workers inverted the outer test (510) or hoisted the store after both arms (996).

Repair: decomp-repair rule `tested_copy_into_reading_arm` (#6408), 210 -> 0 in one child. `prove_chain` with every family
stopped at 20 after 400 judged variants before it.
