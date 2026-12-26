---
title: m2c's result copy inside an `||`, a 32-byte list saved as one record, and a sqrtf fallback (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

Three N64 functions, all `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, scores from the local judge, the final 0 from the
app's.

**The copy into `$v0` at a function's end is GCC's, not the source's (123 instructions, 1090 -> 0).** m2c's
`if (A || (v = s, B)) { v = 0; } return v;` is `if (A || B) { s = 0; } return s;`. The adjacent float globals as
arrays (`neighbour_globals_as_record`, twice) gave 30. The flag alone is then worse (60: `$s0` and `$s1` exchanged). With
m2c's `temp_X` and `temp_X_2`, one halfword read twice, as one local the flag has the lower priority and it is 0.
decomp-repair #6576: `comma_carried_result_reset`, `comma_carried_result_reset_shared_temp`.

**Two rounds of `lwl`/`swl` over 16 bytes each are one 32-byte record (160 instructions, 1140 -> 0).** GCC copies a constant
unaligned block of up to 32 bytes inline as two rounds of four words. Written as two 16-byte records the instructions
are the same, but `arg0 + 16` counts as more uses of `arg0` and exchanges it with a neighbour (`$s4` for `$s5`, 205
against 0). With it:
- the count is an `s16` that takes the fallback itself (`if (n == 0) { ..; n = old; } return n;`, 515 -> 205; the
  `s16` alone 515);
- a call's result copied once more (`$s0`, then `$s3`) is an inline getter's return value or a second local (896 -> 105);
- `idx[n] = i; n++;`, not `idx[n++] = i;`, which leaves a `move` (105 -> 0).

From the old best, by the library: 1140 -> 550 -> 240 -> 35 -> 15 -> 0. decomp-repair #6586:
`adjacent_block_saves_one_record`, `halfword_count_or_fallback_result`.

**A distance helper (42 instructions, 1112 -> 0)** needed nothing new: `sqrtf_nan_fallback` (85), then
`guard_tail_return_hoist` (the zero test as an early return).
