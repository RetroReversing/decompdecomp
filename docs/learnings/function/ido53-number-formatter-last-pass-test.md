---
title: IDO 5.3 -O2, `i + 1` computed on every path of a loop and copied back (`addiu $v1, $s4, 1; ..; move $s4, $v1`) is a last-pass test `i == n - 1` (1457 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 207-instruction N64 number formatter: it counts the digits of a value in a base (a `u16` count, `andi $t7, $v0, 0xFFFF; move $v0, $t7`, the
sign of IDO 5.3), then writes them backwards into a buffer, padded on either side, and steps the caller's position. The project's profile is
ido-7.1, and the saved best stood at 2771 there (3065 under ido-5.3). Written plainly from the listing, the function was 2370 under ido-5.3 at
the first compile.

## Source changes and scores (exact judge, isolated; the app recorded 0)

| change | score |
| --- | --- |
| typed rewrite from the listing | 2370 |
| the last sum made in the local (`pos = pos + width + 1; *arg2 = pos;`) | 2360 |
| the `u16` flag tested as `neg`, not `neg != 0` (it then spills as a halfword to its own home) | 1457 |
| the last pass tested as `i == width - 1`, not `i + 1 == width` | 2 |
| the spilled `u16` flag declared first of the three `u16` locals | 0 |

`i + 1 == n`, `n == i + 1`, `n == 1 + i`, and the counter's step written in any other way or place all give the same code: the sum is computed in
the arm that tests it and the loop steps `$s4` itself. `i + 1 >= n` is 127, `!(n - (i + 1))` 1417, a local `next = i + 1` 2152. With
`i == n - 1` uopt shares `i + 1` with the step on every path.

On the finished source, taken back one at a time: `v = (v + 1) & 0xFFFF` on an `s32` for the `u16` count 548; the digit's quotient before its
store 715 worse in the chain; an `s32` remainder masked at each use 925; the buffer's address as a cursor 2101; two counters 1302; the position
loaded where it is first used 1480. A guarded `do`/`while` is as good as a `for` for the first loop (0) but not for the second (320).

The same source under ido-7.1: 210.

## From m2c's draft

13726 -> 0 by a greedy chain: `raw_store_width` 6896, `masked_word_step_u16_local` 6701, `m2c_next_counter_copy_cursor_for` 5029,
`narrowed_remainder_digit_store_first` 3409, `truth_test_zero_compare_drop` 2844, `out_position_read_at_entry_compound` 1302,
`m2c_register_counter_suffix_merge` and `negated_parameter_copy_macro` 21, `ido_spill_home_order` 0. The four named here for the first time are
JSON rules of RetroReversing/decomp-repair#5657.

## Evidence

One function; the last-pass test's effect is measured on it alone, with the seven spellings above as controls.
