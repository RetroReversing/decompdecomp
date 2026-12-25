---
title: IDO -O2, a pass over active entities that rescales the view volume, four products in locals and a two-literal packet on one line (3092 -> 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

## Case

A 207-instruction N64 display-list pass. For each active entity it measures the distance to the camera, scales the view volume's edges to a
new near plane, uploads the matrix, sends a perspective-normalise packet, picks a level of detail and calls one of two drawers. Saved best 2477,
m2c's untouched draft 3092. The same source scores 0 under IDO 5.3 and under IDO 7.1: nothing in the function tells the two apart, so the
function's profile was left alone.

## The signs

- `lwc1 0x12C($s2)` before `lwc1 0x128($s2)`, and three of the four `mul.s` results in `$fv1`, `$fa0`, `$fa1` before the `mfc1`s: the products are
  named, and the stack argument's is computed before `$a3`'s.
- `sw $t4, 0x4($v1); sw $t3, 0x0($v1)` for a packet of two literals: a macro on one source line. On two lines as1 stores the first word first.
- `addiu $s5, $sp, K` above the loop and `move $a0, $s5` for two calls: both callees take the block's address as a pointer.
- `andi $a2, $v0, 0xFF` straight from a call's result: the callees' third parameter is a `u8`.
- `lui $at; lwc1 $fs5, %lo(D)($at)` above a loop with calls: a float literal of the source. A global would be read again in every pass.

## Source changes and scores (isolated judge; the app recorded 0)

A typed source written from the target, four compiles:

| Source | Score |
| --- | --- |
| records typed, the limit read from the global | 2812 |
| the limit as the literal in the ROM (`0.1f`) | 1907 |
| the far plane before the clamp, the four products in locals (left, right, top, bottom), the packet's stores exchanged | 1325 |
| the unclamped depth in a local of its own, `&proj` passed to a pointer parameter, the packet in order but on one line | 0 |

Neutral in the finished source: `continue` or nesting, a named model index, a record cursor per packet or one for both. Not neutral: the cursor
written `g = gfx; gfx = g + 1;` in place of `gfx++` (45 and 80), and the level-of-detail record reached by a byte sum in place of a subscript (125).

## From the draft with rules

Each row is the draft's score after the step, then what leaving the step out of the finished chain costs.

| Step | Score | Left out |
| --- | --- | --- |
| `m2c_masked_byte_result_copy_parameter_u8` | 2377 | 653 |
| `m2c_frame_address_word_parameter_pointer` | 1883 | 500 |
| `m2c_halfword_index_table_offset_loop_for` | 1903 | 255 |
| `m2c_call_four_scaled_floats_locals` | 818 | 1088 |
| `m2c_pointer_table_load_before_record_differences` | 753 | 65 |
| `m2c_member_table_byte_row_subscript` (widened to a decimal size) | 628 | 125 |
| `global_packet_typed_postincrement` | 608 | 45 |
| `global_packet_split_stores_postincrement` (the packet stored second word first) | 188 | 285 |
| `m2c_member_float_temps_inline` | 183 | 8 |
| `m2c_unread_scalars_drop_all` | 183 | 3 |
| by hand: the hoisted `t = G;` above the loop dropped and `t` written as the literal read from the ROM | 3 | 183 |
| `m2c_address_only_frame_matrix_slots` (widened to four words above the matrix) | 0 | 3 |

The step by hand is no rule because a rule cannot read the game's data. It is the waiting repair request on float literals loaded through
`lui $at`; here the draft holds the constant in a local set above the loop, which has to go with it.

The third row scores worse where it stands and the tenth level: a search that only takes improvements stops before the loop.

## What is controlled evidence and what is one function

The scores left out are each a single change against the finished chain. That the two compilers agree is this function only.
