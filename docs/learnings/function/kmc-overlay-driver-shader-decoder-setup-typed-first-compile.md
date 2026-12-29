---
title: Four racing-game functions (442 to 611 instructions) typed from the target, and their last edits (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Four functions of an N64 racing game whose saved bests were at 11085 to 30240 (m2c drafts and one rewrite). Each was
written once from the target with the records of its matched neighbours. No profile was changed.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, confirmed by `compile_and_diff`; the app recorded 0 for all four:
- Avoidance step of a computer driver (611; 11085; 2397 -> 0): one local for each value instead of one `d` for five; `if (x != 0.0f)
  { v = .. / x; } else { v = 0.0f; }`, the division first (460 alone); a second squared length through the `dx`, `dz` of the
  first (47 alone; two fresh locals: 47 too).
- Value decoder (488; 30240; 6245 -> 0): `if (v >= A && v < B) .. else if (v < D && v >= C) .. else ..` is a `switch` with
  two runs of four cases and a default (245). GCC folds the ladder to `addiu; sltiu`; the switch's tree is `slti; bnez; slti;
  beqz`. Then a member tested and used in both arms is read into the result itself, `v = p->x; if (v < 0.0f) v = (v - w) * K;`.
- Vertex shader (442; 25737; 17696 -> 0): colour bytes kept in `s16` locals, not `u8`, and a stepped vertex pointer, not `vtx[i]` (980 together: the target has `move` copies of
  them before the loop, which are sign extensions combine folded, and signed `slt`); `v++, i++` in the header, not `i++, v++` (640);
  the far end of a blend, `r1` in `r0 + (r1 - r0) * f`, as `s32` (0; any one of the three or all). loop.c lowers its threshold
  with each extension it moves out, so one extension less lets the last one move, the target's extra `move` and `$s5`.
- Screen setup (552; 18475; 640 -> 0): camera, viewport and light records, `0` as the float literal. One viewport of three sets
  `vscale[2]`, `vtrans[2]`, `vscale[3]`, `vtrans[3]` in that order; the other two array by array.

"Alone" is the exact source with that one edit undone. decomp-repair #8273 has a rule for each edit the library did not make:
`later_squared_length_in_earlier_deltas`, `two_range_ladder_case_ranges_switch`, `tested_member_read_into_arm_result`,
`narrow_blend_end_snapshot_widen`, `viewport_z_members_set_in_pairs`. The library already swaps the division's arms
(`branch_orientation`) and the header's steps (`for_step_order`).

Failed experiments that would otherwise be repeated:

- Shader: an end colour as `u8` or `u16` instead of `s32`: 255. The lamp colour as `s32`: 640 to 1930. `if`/`else` for the
  clamps' `?:`, or the flag as a scalar extern: 640, unchanged.
- `prove_chain.py` on a body written as a function-like macro offers next to nothing for it: expand the macro first.

What is controlled evidence and what is one function:

The edits marked "alone" are controlled within their function. **The judge does not compare a double literal's value:** the
driver was "byte-identical" with `1.1` where the ROM's word is `1.0`. Read each `ldc1` constant from the ROM (`read_data` did not
have this overlay's data; the text's ROM offset gives it) and check jump tables the same way.
