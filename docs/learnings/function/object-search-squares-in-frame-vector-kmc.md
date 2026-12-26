---
title: KMC GCC object search whose squared distances are stored in the frame and never read
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A 68-instruction N64 search of a pointer table for the object under a point. The target stores two squared differences
(`mul.s; swc1 $f, 0x10($sp)` and `0x18($sp)`) that nothing reads back: they are `d.x` and `d.z` of a local three-float
vector, set to the squares and tested from their registers. m2c drops the stores and keeps two scalars, so the frame is
16 bytes too small.

Judged: saved best (m2c's `goto` loop with one `||` chain of misses) 1684; the `for` with nested tests and an early
`return` 1200; the squares in a frame vector as well 75; the element's record pointer read before the squares 15; the
height test written `arg0->y > a->y` (the parameter's load first) 0. The two steps of the `for` go in the target's order,
`p++, i++`. The squares as `d.x = A - B; d.z = C - D; d.x *= d.x; d.z *= d.z;` scored about 450 more.

decomp-repair: `m2c_goto_search_or_chain_nested_for`, `squared_differences_kept_in_frame_vector_ends`, then the shipped
`store_run_move` and `float_compare_sides_swap`.
