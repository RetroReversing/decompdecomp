---
title: sn n64 281 record pointer and offset registers swapped under m2c cursor loops
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
evidence: observation
date: 2026-12-29
---

A 365-instruction image loader, `sn-n64-281` `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float` `-mfp64`. The m2c draft (goto loop inside `do {} while (0)`,
cursors stepped by 8 and 4) stalled at 435 with the record pointer and the loop offset in each other's saved
registers (global.c priorities 0.290 and 0.269). Exact with the record typed (96 entries of stride 8, 96 words),
two indexed `for` loops, `i = 0;` after the second call of the block, and a pointer local of its own for the early
return branch. Removing the goto loop or the wrapper alone was worse (625 to 1025). One function.
