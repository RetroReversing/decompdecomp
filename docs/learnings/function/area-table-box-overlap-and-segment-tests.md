---
title: area table box overlap and segment tests
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Seven functions of one N64 source file that walk a table of 16-byte area records (`s16` box sides, a slope type and an
`f32` slope). Each was written once from the target with the matched neighbours' record type, then tuned; the running
app judged all of them 0 under the function's own profile.

| Function | Instructions | Saved best | First typed form | What closed it |
|---|---|---|---|---|
| func_800344B8 | 60 | 2390 | 2285 | `static inline u8` overlap test with a ladder of `return 0;` |
| func_8003423C | 64 | 4350 | 4135 | the same helper; its first and third tests written `bx0 > ax1` (55 -> 0) |
| func_80033C6C | 109 | 3465 | 760 | `table[k] & flag` order, a counter of its own for the second loop, the first counter zeroed twice |
| func_80034748 | 245 | 4376 | 1330 | two guard returns joined with an or, and the product after the arms through an `s32` |
| func_80034B1C | 332 | 4705 | 515 | halfword mask and helper result, `for` steps in the order pointer, record, counter |
| func_800334F8 | 219 | 13083 | 330 | `cx[j] > r->x0` for `r->x0 < cx[j]`, and `r++, i++` |
| func_8003504C | 796 | 19640 | 300 | `t = num; t /= den;` for `t = num / den;` |

What the compiler does with them:

- A box overlap whose target has `bnez $v0, L; move $v0, $zero` for each pair, `li $v0, 1` and `andi $v0, $v0, 0xFF` at
  the join is an inlined `u8` function with one `return 0;` per pair. Written as one `return a && b && c && d;` the
  same helper gives `xori` and `and` (2285). A range test of a point (func_800345A8) is the `&&` form, so look at the
  target for `xori` before choosing.
- `r->x0 < cx[j]` as the first test of an inner loop loads the member first and the loop pass moves that `lh` out of
  the loop; `cx[j] > r->x0` keeps it inside (270 -> 0).
- An inlined ladder that picks a flag byte leaves it in a scratch register, copied to a saved one before the loop
  (`addu $s4, $a1, $zero`), only when both the helper's return type and the local are `s16`. From 325: helper alone
  1795, local alone 1585, both 0.
- `if (a < K && d < 0) return 0; if (a >= K && d > 0) return 0;` as one condition joined with an or lets cse carry the
  loaded angle and constant into the second half (1330 -> 590); as two statements both are loaded again.
- MIN and MAX as plain ternary macros gave a segment's height range test exactly, copied into four switch arms.

Failed on the way: every order of the first two zeros and the record pointer in func_80033C6C with one counter for both
loops (80 to 85); block-scoped `den` and `t` in func_8003504C (320); `u8`, `u16` and `s32` pairs for the mask.

One function each, except the overlap helper (exact in two functions). Repairs: decomp-repair
`box_overlap_byte_predicate`, `guarded_walk_found_flag_break_halfword_for`, `inline_mask_ladder_result_halfword`,
`float_quotient_every_site_divided_in_place`.
