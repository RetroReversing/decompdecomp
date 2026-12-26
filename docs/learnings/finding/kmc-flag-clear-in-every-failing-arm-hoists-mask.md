---
title: A flag cleared through an inline helper in every failing arm keeps its mask in a saved register, and an inline getter bound keeps the loop test at the top (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 562-instruction N64 pass over all objects that marks which are in view (the function's own profile, `-G0 -mips3 -mgp32
-mfp32 -O2`). The target holds `-3` in a saved register over the whole loop (`addiu $s7, $zero, -3; .. lhu; and $v0, $v0, $s7;
sh`) with a single clear in the code, and tests the loop's bound at the top (`lh; sll; sra; slt; beqz <end>`) with every
`continue` jumping back there.

The source change, and the measured result before and after (scores, the judge used; `fast_judge.py`, then `compile_and_diff`):

| edit | before | after |
| --- | --- | --- |
| m2c's draft written once from the target with typed records and `static inline u8` flag predicates | 24648 | 5542 |
| the position one vector (`&cam.x, &cam.y, &cam.z`), the box read through one `Anim *` per arm, the mask word in an `s16` before the call | 5542 | 3760 |
| the bound `i < D_X` through `static inline s16 count(void) { return D_X; }` | 3760 | 1505 |
| the found flag `s16`, the box pointer local to each `case` | 1505 | 735 |
| `x &= ~2;` repeated in an `else` of each of five nested tests | 735 | 735 |
| the same five through `static inline void clr(Ent *o, s32 m) { o->flags &= ~m; }` | 735 | 104 |
| the last local 12 bytes, not 20 | 104 | 80 |
| the two innermost tests joined by `&&`, so four clears | 80 | 0 |

Why: with one clear (or with the constant written in the statement) the `and` becomes `andi 0xFFFD`. The helper's `s32` parameter
makes `-3` a register load first, and the loop pass moves it out of the loop only when several loads of the same constant are
found; cross-jumping merges the clears into one afterwards. The number of copies also sets the register's rank: five took the
register of the constant 1 and of the counter, four gave the target's order, three (the first test's clear moved out) cost 280.
The getter: a plain `i < D_X` is copied to the loop's bottom, an inlined body in the condition is not.

Failed: an `s16` flags member (1304), an `s32` or `u8` found flag (1505, 1305).

Repairs: decomp-repair #6851, `shared_flag_clear_into_failing_arms_inline` (757 -> 0) and `loop_bound_global_inline_getter`
(3760 -> 1505).
