---
title: kmc one shot body weights table index
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-29
---

offroad-2 func_80042600 (58 instructions, N64): a clamped float scaled by 256, interpolated in a table that is read
above a base pointer for positive values and below it for negative ones. Exact profile
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`, applied to this function only.

Two edits, measured with the app's judge. Wrapping the body after the declarations, through the final `return`, in
`do { } while (0)`, and writing the negative arm as `base -= i; a = -base[0]; t = a + base[-1];`: 0. From the 15-point
start (`a = -base[-i]; t = a + base[-i - 1];`, no wrapper, 3 register rows: the negative arm's address in $v0 instead
of $a0): the pointer edit alone 55, the wrapper alone 15.

Why (from `explain_regs.py`): after the pointer edit the pointer has 9 refs / 15 live (priority 1.80) and the index
4 refs / 5 live (1.60), so the pointer takes $v1. References inside a loop count more, which puts the index first.

Failed: a fresh pointer in either arm, `a = base[i]` in the positive arm, integer address arithmetic, moving
`base = &D` elsewhere, statement order in the arms (all 15 or 55). A `do { } while (0)` around only the index
statements gets the registers right but moves the compare below the truncate (320). `while (1)` and `for (;;)`
around the body also give 0; `if (1)` gives 55.

One function, not a controlled experiment. Rule: decomp-repair `one_shot_body_negative_index_in_place` (#8087).
