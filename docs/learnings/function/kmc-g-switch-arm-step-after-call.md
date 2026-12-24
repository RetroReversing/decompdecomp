---
title: A switch arm's parameter step is written after the call that ends the arm
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

A 220-instruction object set-up function: a jump-table `switch` whose arms store constants into a record, load four
float constants into `$fv0..$ft1` and end in a shared `swc1`/`jal` tail, with a byte parameter stepped by a different
constant in each arm (`addiu $s2, $s2, K` after the float loads). Project profile wrong; the matched neighbours'
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` was right.

The source change, and the measured result before and after (scores, the app's judge):

- Float locals set per arm and stored once after the switch, `default: goto` past them: 1265.
- Each arm's own field stores, float stores and call written in the arm (jump2 cross-jumps the shared tail), the
  parameter step at the arm's head: 630. All registers right, only the arm's first instructions out of order.
- `frame += K;` after the arm's call, before `break;`: 0 (decomp-repair rule `case_arm_step_after_call`, 630 -> 0
  in one child).

Failed experiments that would otherwise be repeated:

- Matrix address and angle as locals, and every order of the step among the stores before the call: 630 all.
- The step after the call with the float stores still shared after the switch: 6360.
- `-O1 -g` 2465, `-O2` 3985, `-O2 -g -fno-schedule-insns` 1665 on the 1265 source.

What is controlled evidence and what is one function: one function.
