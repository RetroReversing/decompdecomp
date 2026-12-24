---
title: A table base and a member pointer held in locals before a loop call set the order they are hoisted in (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An N64 routine (SN GCC 2.8.1, -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64) with a phase switch, a loop
copying a byte into listed records and a loop over later places that calls with `TABLE[p->sub.config].scale`. The
target builds `&TABLE` into one saved register and then `p + 0x24` into another before the second loop, and reads the
index as `lw $v1, 4($s4)`.

The source change, and the measured result before and after (scores, the judge used):

Inside the loop, `table = TABLE; sub = &p->sub;` before the call, then `table[sub->config].scale`: exact (0).
From the same source with `TABLE[p->sub.config]`: 850. The pointer local alone: 210 (the two hoisted addresses in the
wrong order). The base local alone: 850. decomp-repair rule `loop_table_base_member_pointer` writes both at once.

The rest of the typed rewrite that mattered (each measured by undoing it from the exact source): the stored byte
computed through an `s32` local (`v = p->rank + 1; p->byte = v;`, else `lbu` of the low byte, 200), the guards as
`(p->mode ^ 1) == 0` and `(p->mode ^ 2) != 0` for the target's `xori` (385, 405), and the first loop as
`while (1) { if (i >= p->count) break; idx = order[i]; i++; ... }` (`while (i < n) x[order[i++]]` is 1050, the same
loop with `order[i++]` inside the `while (1)` 50).

Failed experiments that would otherwise be repeated:

An inline helper that returns the element or the field from `&p->sub` stays at 210.

What is controlled evidence and what is one function:

One function. The hoisting order follows the order of the invariants in the loop body.
