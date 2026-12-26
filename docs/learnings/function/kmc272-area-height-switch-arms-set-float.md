---
title: A switch whose arms set the float itself keeps a later load below the conversion
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two sibling N64 searches over 16-byte area records (83 and 108 instructions): the height of a sloped area under a point,
`y + d * slope`, where a type byte picks which edge `d` is measured from. m2c's compare tree for that byte
(`if (v != 1) { if (v < 2) { d = a; if (v != 0) { d = z; } } else { d = c; if (v != 2) { d = z; } } } else { d = b; }`) is a
`switch` on 0, 1, 2 with a default: 1230 -> 80. The last rows were the load of `slope`, scheduled above the
`mtc1; cvt.s.w` of `d` in ours and below it in the target. The arms set the float: `case 0: h = arg0 - r->x1; break;`,
then `h = r->y + h * r->slope;` (80 -> 0). Each arm then has its own conversion, merged only by the cross-jump after
scheduling, so the load sits in another block and cannot rise. `h = d;` after the switch gives 60, not 0.

The larger one keeps two results in the frame (`s32 best[2]`, `lwc1`/`swc1` on `$sp`) and was exact at the first compile
in the same shape (2705 -> 0). Its end is two returns, `if (best[0] != K) { return best[0]; } return best[1];`; the test turned
round or a conditional expression is 15.

decomp-repair: `case_tree_overwritten_default_switch`, `switch_arm_integer_into_float_result` (#6582, the first function alone:
1230 -> 80 -> 0), the tree's `goto` form and `returned_ternary_two_returns` (#6606; the second: 2705 -> 1865 -> 1485, then
`typed_record_loops`, `guard_counter_init_hoist`, `conditional_ternary` to 15, then 0).
