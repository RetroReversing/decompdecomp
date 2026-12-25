---
title: Two frame floats as one array give IDO 5.3 locals their own spill homes; `v -= 1` and `v--` number values differently
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a terrain grid's cell lookup, 222
instructions, recorded under IDO 7.1 where 101 attempts had stopped at 3236. The narrowed step (`addiu $a2, $a2, -1;
andi $t5, $a2, 0xFFFF; move $a2, $t5`) said IDO 5.3 -O2. Two floats set at the top (`swc1` to `0x44($sp)` and
`0x40($sp)`) are loaded again at every use, and three values are saved around the one call (`swc1 $f14, 0x1c($sp); swc1
$f12, 0x20($sp); sb $v0, 0x27($sp)`).

The source change, and the measured result before and after (isolated judge, then the app's: 0):

| typed C written from the listing | score |
|---|---|
| members read again where the target keeps them (`p->x` after a store) | 4688 |
| `x0`, `y0` locals for those two members | 63 |
| the halves written as `w * 0.5f` at each use instead of locals | 31 |
| `col -= 1` instead of `col--` | 6 |
| both floats in one `f32 size[2]`, halves as locals set inside the stores, `(f32) col` in a local | 0 |

- **Three spill offsets were all that was left at 6, and no declaration order reached them.** With scalar `w` and `h`,
  the half is a shared value uopt spills to a slot of its own, and each other value shared around it (the `int` copies of
  two `u16` counters, a byte member) took a slot too: three unwanted words. With `size[2]` the half is a local spilled
  to its own home and those slots were gone, so the locals' order alone placed the three saves (the flag and the two
  halves declared last).
- **`col -= 1` and `col--` on a `u16` give the same instructions but not the same registers**: with `--` a byte member and
  a counter's copy swapped `$a0` and `$a1` (25 points).
- **With the array, where the half is set decides the product's operand order.** `half = size[1] * 0.5f;` before the store
  gave `mul.s $f10, $f8, $f4` whichever way the product was written (135); `*out = x - col * size[1] - x0 - (half = size[1]
  * 0.5f);` gave the target's `mul.s $f10, $f4, $f8` (0).

From m2c's untouched draft the same end is reached by rules, 7293 -> 5556 -> 5207 -> 787 -> 648 -> 108 -> 48 -> 48 -> 38 ->
0: `m2c_masked_quotient_step_u16_local`, `m2c_masked_conversion_clamp_u16_local`, `ido_scaled_frame_float_pair_array`,
`m2c_subtracted_temp_assigned_in_store`, `m2c_bounds_flag_chain_reread`, `m2c_member_table_byte_row_subscript`,
`field_pointer_local_read_again`, `m2c_index_sum_byte_factor_member`, `m2c_spill_copies_three_locals_declared_last`
(decomp-repair #5680; all but the seventh are new there).

Failed experiments that would otherwise be repeated: a struct of two floats behaves as two scalars (frame `-0x58`);
`&w; &h;` as statements change nothing; pointers to the scalars (`*pw`) scored 490 at best; `int` copies of the counters
as locals (39 at best), quotient locals (34 or no change), and sharing locals between the counters and the
digits (91 at best) did not remove the slots; `w / 2` keeps the divide (890).

What is controlled evidence and what is one function: every row is one edit scored on this function by the app's judge.
That shared values get no slot once the pair is an array is read off the frames of about sixty variants, not from uopt's
source, so the reason is a hypothesis.
