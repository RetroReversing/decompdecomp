---
title: IDO 5.3 keeps a temporary for an argument's shift where 7.1 works in place; a compared field live in $a2 is a variadic argument
kind: finding
compiler: ido-5.3 / ido-7.1 -O2 -mips2
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 3261-instruction results-screen drawer (N64), saved at 440 under `ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul -woff 649,838,712`. Its tail formats a number into a 12-byte buffer, keeps `x = 10 - strLen(buf) % 10` in a
frame word across a call and draws at `x * 8 + 0xBE`.

The source change, and the measured result before and after (scores, the judge used):

1. The target loads the field it compares into an argument register, not a temporary (`lw $a2, 0xA0($s0)` ... `slt $at, $a2,
   $t0; bnez $at, ELSE`), and the call in ELSE sets only `$a0` (in the branch's delay slot) and `$a1`. The field is that call's
   third argument: `formatText(buf, fmt)` -> `formatText(buf, fmt, p->mA0)`. With the searched best's scaffolding written out
   first (a call nested as another call's float argument, `(t = f, t < sum) == 0`, `u ^ 0`): 440 -> 535 -> 205 (isolated judge).
2. The last rows, twice: target `lw $a0, x; sll $t4, $a0, 3; addiu $a0, $t4, 0xBE`, ours `sll $a0, $a0, 3; addiu $a0, $a0,
   0xBE`. The same C is exact under `ido-5.3` with the same flags (205 -> 0, applied as a per-function profile). A matched
   sibling in the same file has the same rows.

Failed experiments that would otherwise be repeated:

Under 7.1, about forty spellings left the shift in place: operand order, `<< 3`, casts, `u32`/`volatile`/`register` for the
local, an array element, a position local, a second local per arm, the width held in a local, prototypes with and without
parameters, a later reuse of the local. `prove_chain.py --families all` found no child in 400 on the saved best.

What is controlled evidence and what is one function:

One function. The 5.3/7.1 difference for `x * k + C` as a call's first argument was measured only here; that the sibling
shows the same rows is an observation, not a controlled test.
