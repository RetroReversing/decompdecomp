---
title: Constants masked and combined as `2 & 0xFFFF` and `(2 | 1)` in a texture-load draft are `u16` size locals (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 219-instruction N64 leaf under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`: it fills six halfwords of a ring buffer with
one colour, uploads them as a small 16-bit texture and draws one rectangle, 15 packets through the caller's cursor. The best
after several attempts was still m2c's draft (19122), and a hand rewrite with the sizes written as numbers came out at 114
instructions, half the target.

The sign: the target loads 2 into two saved registers and computes MIN, CALC_DXT, the tile's line and its corners at run
time from `andi $a2, $s5, 0xFFFF` and `ori $v0, $s7, 0x1`. m2c folds the constant into each read, `2 & 0xFFFF`, `(2 | 1)`.

The source change, and the measured result before and after (scores, the judge used):

`u16 w, h;` set to 2 and given to the SDK's `gDPLoadTextureBlock` parts as `w` and `h + 1`, on `Gfx *_g = gfx++` packets. cse does
not carry the constants past the ring's `if` and the fill loop, so nothing folds.

- Typed from the target with the macros of two matched sibling drawers: 2957 at the first compile.
- The position's two halfwords read from the record before the first packet, not after the fifth: 0 (byte-identical in the app).

The same from m2c's draft, by library steps alone (isolated app judge):

| step | score |
|---|---|
| draft | 19122 |
| `m2c_load_block_dxt_ladder_expression` (its second place) | 23317 |
| `m2c_folded_halfword_constant_locals` | 14637 |
| `m2c_loaded_cursor_packet_arms` (a word over several `if`s) | 5560 |
| `halfword_constant_local_set_at_cursor_load` | 5175 |
| `gbi_settile_line_from_width_test` | 3685 |
| `const_read`, `masked_counters_plain`, `raw_store_width`, a mined rule, `m2c_refinement`, `goto_draft_restructured`, `or_chain_order` | 205 |
| `constant_local_narrow` | 0 |

Failed experiments that would otherwise be repeated:

- One local for both sizes: 7307 where two give 6815, both on the draft with its packets as blocks.
- `((w != 0) << 9)`, as the target's `sltu; sll 9` reads, becomes a branch with two constants; the macro's
  `((w * 2 + 7) >> 3) << 9` is what GCC turns into the `sltu` (1865 -> 745).
- The position read through an inline helper with two addressed locals, as in the siblings: 3150.

What is controlled evidence and what is one function:

The scores are one function's. That a constant local crosses the `if` and the loop unfolded is read from the target and from
these compiles, not from cse.c.
