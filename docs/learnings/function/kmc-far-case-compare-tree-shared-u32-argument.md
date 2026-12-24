---
title: a compare tree for dense switch values needs a far case beside default; a float-scaled u32 argument shared in one local
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 259-instruction N64 sound trigger (KMC GCC 2.7.2, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`): two switches on a
looked-up code (values 4 and 10 to 14, and 0, 4, 10 to 14), then `arg2 * 255.0f + 0.0f` passed as a `u32` at three calls.

Edits, judged with the app's judge (`fast_judge.py`, then `suggest`):

- A plain typed rewrite with real switches: 9975, because six dense values make GCC 2.7.2 write a jump table.
- `case 0x63:` beside `default:` in both (the code the lookup returns for unknown input): the range passes ten per case,
  so the tree appears and the far compare is deleted. 3945.
- One `u32` local for the converted value at all three calls (the target keeps it in `$s0` each time): 0.
  In the arm with no earlier call, the assignment goes above the two plain stores.

The saved best (an m2c if-ladder, 7880; 6075 under `-g`) was not needed. `prove_chain.py --families all` on the
rewrite stalled at 3010 (400-variant cap). Both steps are now decomp-repair rules `switch_far_case_with_default` and
`shared_converted_call_argument` (RetroReversing/decomp-repair#5350). One function.
