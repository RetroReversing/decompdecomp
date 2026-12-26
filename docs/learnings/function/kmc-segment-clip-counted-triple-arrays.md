---
title: A count that is a member of its arrays' record is read again after every store, and one candidate pair serves every clip block (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 321-instruction N64 routine that clips a camera's move against a wall box (four flag tests, four `if (side & K)`
blocks) and writes the point found into two parallel arrays of x/y/z triples. m2c's draft scored 7535, the saved best
5240. Scores are the app's judge.

**One typed rewrite from the target was exact at the first compile.** What decided it, each measured from the draft:

- **The count is a member of the record that holds both arrays.** The target loads the count's address once (`lui; addiu
  $a2`), forms the record from it (`addiu $a0, $a2, -0x2C0`) and loads the count again before each of six stores. Written
  `R.a[R.n].x = R.b[R.n].x = v;` it does that; with the count an `extern s16` of its own cse keeps the first load
  (5240 -> 555, the rest of the draft unchanged). `f32 a[5][3]` and an array of x/y/z structs give the same code. m2c's
  `&D_N - 0x2C0` on an `s16` is twice the distance.
- **`if ((x <= X) & (z <= Z))`, not two 0/1 locals**, with each block's `flags & K` in its own test. m2c shows the mask, which
  sits in a delay slot, as a local set on both ways with a `goto` into the `else`. The masks alone 555 -> 270, the
  comparisons alone 860, both 245.
- **One `x`, `z` pair for all the blocks**, not a local per block (245 -> 10).
- The first parameter is `u8` (10 -> 0).

**From m2c's draft the library now gets there** with three JSON rules (decomp-repair #6995):
`m2c_two_triple_arrays_counted_by_own_member` (7535 -> 555), `m2c_float_flag_pairs_with_slot_masks` (245),
`float_limit_candidates_one_local_pair` (10), then the existing `masked_parameter_narrow` (0).

Dead ends: typing each symbol as its own record array (`m2c_symbol_offset_stores_record_array_members`, 5065) and
correcting only the float stores' types (4760) leave the count a scalar. From the 245 state the greedy chain without the
third rule merged locals one block at a time and stood at 100 after 400 variants.

One function; why sharing the pair moves the float registers was not checked in the compiler's dumps.
