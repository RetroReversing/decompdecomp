---
title: A draft in the thousands because a call lost its stack arguments, converted from float locals (KMC GCC 2.7.2 -O2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 180-instruction N64 routine, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, that turns an offset with a rotate helper
(`rotate(angle, &z, &y)`), corrects the angle with an inline square root and passes both components to a nine-parameter
call. m2c's draft had stayed at 8102. Written once from the target with the matched callees' prototypes, it was **0** at
the first compile. Judged with `fast_judge.py`, then recorded as matched by the app.

What the draft had wrong, each edit alone and then together:

| edit | alone | cumulative |
|---|---|---|
| the NaN-checked root read as two arms, `t = sqrtf(e); if (t == t) { v = -t; } else { v = -f(e); }`, as `v = -sqrtf(e);` | 7532 | 7532 |
| the other root's retry, `if (v != v) { v = f(e); }`, dropped | 7722 | 7152 |
| the rotate helper's stray word argument dropped and its prototype `(f32, f32 *, f32 *)` instead of `()` | 6953 | 5843 |
| the last call written in each arm with all nine arguments, `f(0, G, 0, -y, -z, 0, 0, 0, -1)` | 3480 | 490 |
| the constants stored to the passed floats after the record copies | | 0 |

- `sw` to `0x10($sp)`..`0x20($sp)` in both arms before one shared `jal` are stack arguments. m2c loses them when its
  prototype for the callee is short. `lwc1; neg.s; trunc.w.s; mfc1; sll 16; sra 16; sw` is one `s16` argument, `-z`.
- A word m2c passes between a float first argument and the next one was only left in `$a0`, which a float in `$f12` skips.
- `bc1tl` with `neg.s` in its slot, then `jal; nop; j; neg.s`, is `-sqrtf(e)`: the negation is in the slot and
  again after the fallback call.

decomp-repair: rule `sqrtf_nan_check_result_in_both_arms`, an extended `stray_word_before_two_frame_addresses`, then
`sqrtf_nan_fallback` and, for the last row, `scaled_argument_local_split`. The lost arguments still need a change to
`lost_call_arguments` (on the repair list). This is one function; the scores are one edit at a time on the same draft.
