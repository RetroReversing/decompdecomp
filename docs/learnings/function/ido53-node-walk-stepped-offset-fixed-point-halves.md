---
title: IDO 5.3 -O2: a fixed-point low half stored masked takes a temporary with no andi, and a goto walk with a stepped offset is an indexed for (9845 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 214-instruction N64 scene-object drawer (`aero-fighters-assaul` `func_8022F7F4`, since named `drawModelRotated`): it writes a
rotation and scale into a fixed-point matrix as halfword halves (`mfc1; sra; sh; sh`), walks a table of 0x24-byte nodes, passes a
64-byte matrix by value (a three-word copy through `$at`), runs each node's display states in an inner loop, pops matrices, and
puts four saved words back. m2c's draft has gotos into an `else` arm, a byte offset stepped beside the counter
(`addiu $s5, $s5, 0x24`) and guarded `do { } while (v != n)` loops. It does not link before the by-value call is rewritten.

The source change, and the measured result before and after (`fast_judge` under ido-5.3, then the app's own trial, exact):

The library alone takes the untouched draft to 0. decomp-repair #5718 has the rules marked *; the rest were there.

| Step | Score |
|---|---|
| m2c_block_argument_by_value | 9845 |
| m2c_float_parameter_copies_in_place *: `arg3 /= len`, not a copy | 7403 |
| m2c_ido_record_walk_goto_break_continue_for *: an indexed `for` with `continue` and `break`, no stepped offset | 4998 |
| m2c_fixed_point_halves_stored *: `sh` stores, the low half `v & 0xFFFF` | 3349 |
| m2c_element_address_temp_fields_subscripted *: `nodes[i].b[6]` | 2262 |
| m2c_masked_byte_parameters_u8 (widened *): `u8`, masks dropped | 1844 |
| ido_spill_home_order, statement_slide twice | 910 |
| m2c_ido_guarded_ne_do_while_for * | 805 |
| m2c_or_comma_one_flag_if_else | 715 |
| m2c_suffixed_webs_one_local * | 630 |
| m2c_scaled_call_argument_record_subscript * | 30 |
| statement_slide twice | 0 |

What each spelling is worth, one edit undone at a time from an exact source:

- **The low half's mask.** `m->f[0][0] = v & 0xFFFF;` stored with `sh` leaves no `andi`, but ugen spends a temporary on it: with
  `(s16) v` every later `$tN` is one off (355). Masking the high half too is as wrong (355 to 370).
- **The last-node test.** `i == lod->count - 1`, or `i + 1 == lod->count` with `count` a record's member. With the count read as
  `*(u8 *) (p + 4)`, `(i + 1) == count` shares its sum with the loop's step (1705).
- A pointer local for the element (`e = &nodes[i]; e->b[6] - e->b[0x2A]`) instead of two subscripts: 849.
- `s32` for the byte parameter: 315. Copies of the float parameters: 2521. A byte sum for the call's element address: 600.

Failed experiments that would otherwise be repeated:

- The fixed-point expressions written into the stores, with no local: 30.
- One counter shared by the inner loops and the visible flag: 11. The counters are one local, the flag another.
- A pop count for each of its two uses: 621.
- In the greedy chain, the `u8` parameter without the mask dropped goes up (1071 -> 1124) and the chain stops there. With the mask
  dropped it goes down (878). Merging one numbered local at a time gains nothing; all together they do.

What is controlled evidence and what is one function:

One function. The scores are measured. That ugen takes a temporary for a mask as1 then drops is read from the register numbers, not
from ugen's code. Under another function's own profile the widened byte-parameter rule also lowered three matched functions' drafts
(502 -> 292, 11535 -> 11145, 3905 -> 3720). ido53-model-part-hit-test-guard-loop-fixed-matrix-by-value is a sibling with the same node walk.
