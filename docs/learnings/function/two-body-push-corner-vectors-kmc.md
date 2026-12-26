---
title: Two bodies pushed apart with four corner tests each, written as frame vectors in plain order (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 457-instruction N64 routine (the function's own profile, `-G0 -mips3 -mgp32 -mfp32 -O2`) that moves one of two objects away from
the other when a line test passes for its centre and the four corners of its box. m2c's draft (32045) had 38 float scalars for the
frame's vectors, calls with stale `$f12`/`$f14` arguments, and the last corner's third element stored far from its first two.

The source change, and the measured result before and after (scores, the judge used; `fast_judge.py`, then `compile_and_diff`):

| edit | before | after |
| --- | --- | --- |
| rewritten once from the target: eleven `{x, y, z}` locals, all corners first and then all moved corners, `sqrtf`, the body written twice | 32045 | 12065 |
| the box read through one pointer local, set once in each half (`an = a->anim;`) | 12065 | 1405 |
| each coordinate truncated right after it is set (`p.x = ..; t.x = p.x; p.y = ..; t.y = p.y;`) | 1405 | 0 |

From the draft, by library steps alone: `frame_float_pair_vector_ends`, `m2c_address_argument_float_guess`, `stack_run_array`,
`callee_arity_trim`, `frame_vector_last_element_store_in_order`, `sqrtf_nan_fallback_store_first`,
`m2c_cached_byte_member_read_again` reach 0 (decomp-repair #6851). Taken greedily, `addressed_frame_record` comes second, pads over a
declared array and ends at 108 (on the repair list).
