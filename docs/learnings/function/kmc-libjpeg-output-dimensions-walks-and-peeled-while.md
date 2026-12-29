---
title: libjpeg's jpeg_calc_output_dimensions is the published C, and 16 untouched frame bytes are its two for loops
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 196-instruction N64 function whose searched best stood at 3153, and at 1110 under `-O1 -fschedule-insns
-fschedule-insns2`. The lower score under another level was misleading: the function is plain `-O2`. What named it was the state
test against 0xCA (202, `DSTATE_READY`), an error record whose code goes to `0x14` and first parameter to `0x18` before
an indirect call, a rounding-up division by 8, 4 and 2, and 0x54-byte component records. Written from libjpeg 6's
`jdmaster.c` with records for the decompressor, the error manager and the component, it was 0 at the first compile.

The target's frame has 16 bytes nothing touches. They are not a local: each of the two `for` loops over the components
keeps 8.

The smallest set of edits from the best, all four needed together (each score is the exact source without that one):
the component scaling as a `for` with a `while` of three tests 1060; the second walk as a `for` 1403; both cursors
from the record's start, not from the member the target's register points at, 3278; the colour count stored in every arm of the
`switch` instead of once after it 550. Record types do not matter: m2c's casts are exact with those four.

In the `while`, the bounds read the start value from the record again: with m2c's copy of it kept 1505. The second
comparison written `bound >= product` instead of `product <= bound` is 30.

Controlled: decomp-repair #8096, `m2c_member_cursor_word_counter_tail_step_for` (3153 -> 2045),
`m2c_peeled_scaled_product_tests_while` (550), then `switch_post_store_into_cases`, which now takes a `default:` (0).
Any order of the three reaches 0.
