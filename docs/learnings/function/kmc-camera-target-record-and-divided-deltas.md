---
title: A camera's neighbouring globals are one record, and three divided deltas are locals set before the adds (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 245-instruction N64 routine that moves a camera's look point towards a target: mode tests on a `u16` (`andi 0x20;
beqz; sltiu 0x40`), one call whose arguments depend on the mode, `sqrt.s` with its `c.eq.s` retry, and three
`sub.s; div.s; add.s` chains. Saved best 4742 (m2c's draft). Scores are the app's judge.

**Typed rewrite, 4742 -> 990 -> 710 -> 0 in three steps:**

- The globals `X - 0x44`, `X`, `X + 0x40`, `X + 0x54` and `X + 0x68` are members of one record. The target forms
  each argument from the address it already holds (`addiu $a0, $a2, 0x40; addiu $a1, $a2, -0x44`), which cse does for
  members of one symbol. The call is written whole in each of the three arms; jump2 merges the tails (990 at the first compile).
- The square root's result is a local of its own. With the distance's local reused, `mov.s $f20, $f0` comes before the
  compare (990 -> 710).
- `v.x += (t.x - v.x) / n;` three times puts the first member's address in a register (`lui; addiu; lwc1 0($v1)`). The
  target reads and writes it through `lui $at`, does all three divisions and only then adds:
  `dx = (t.x - v.x) / n; dy = ..; dz = ..; v.x += dx; v.y += dy; v.z += dz;` (710 -> 0). `v.x = v.x + (..)` compiles as `+=`.

**From m2c's draft the library now gets there too:**

- m2c writes the byte offsets as `&X + 0x40` and `(u16 *) &X - 0x84` on `u16`/`s16` globals, which C doubles:
  `float_pointer_offsets_as_bytes` (4742 -> 4292 alone).
- The callee's output vector is split into `f32 sp18` (passed) and `s32 sp20` (read, never set):
  `m2c_passed_vector_one_unset_word` (4742 -> 3900 alone; 3450 with the one above).
- Then `joined_call_stack_arguments` (2150), `scalar_global_array_view` (560), `masked_flag_join_test` (120),
  `join_tail_arm_inline` (0).

Both rules existed and missed this draft by one guard (decomp-repair #6977). Without them the chain ended at 607: seven
stack rows, because `passed_frame_object` ran its record over the array declared above it, and four doubled offsets.
Correcting either half alone gave 600 or 7.
