---
title: Six neighbouring ray and box helpers were exact from typed vectors and records within a few compiles (2070 to 8662 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What the functions looked like and the exact compiler and flags: six functions of one N64 source file (108 to 368 instructions, the flags
above) that aim a ray, test it against boxes and walk an object list. Their saved bests were m2c's drafts, 2070 to 8662. Each was
rewritten once from the target with one ray record of `f32` vectors, and `sqrtf(x)` for the `sqrt.s; c.eq.s; bc1t; jal` group.

The source changes that decided them (`fast_judge.py`, then the app):
- **A returned vector.** `lw; lw; lw; sw; sw; sw` from the frame to the first argument, then `move $v0`: the function returns a record of
  three floats and m2c's first parameter is the hidden result pointer. 2302 -> 937; with the second frame vector as a record too, 0.
  Its caller does the same three-word copy after the call: `ray->cur = test(box, ray, 1);`.
- **A second float argument that isn't one.** m2c passed `sp30[2]` to a callee although the target never mentions `$f14`: dropped, 100 -> 0.
- **A block written in both arms.** `j` past the `beqz` that guards the same block in the other arm: the source has the block in each arm
  and jump2 merged them. Its float locals are then set in two blocks, so global.c allocates them; a `goto` into the block leaves 85, one
  shared block after the `if` 280.
- **Both quotients first.** `x / 160.0f` and `y / 120.0f` are divided before either is used: two locals set ahead (1395 -> 0).
- **The matched function just before it, inlined.** The first third of the walker is its neighbour's body on a frame record: the
  neighbour's matched C as `static inline`, unchanged, was exact on the first compile (4161 -> 0).

Repairs: decomp-repair rules `hidden_result_frame_array_record_return` (#6696), `unset_second_float_argument_dropped` (#6706),
`screen_quotients_before_scaled_store` and `float_product_temp_into_difference` (#6739). The block in both arms was already `goto_shared_tail`: the library alone takes that function from its saved
best to 0 in six steps, which needs more than the default 400 judged variants (`--max-judged 2500`).

Mirrored arms whose tails jump2 merged behind four labels (8662 -> 0) have each tail written in full and every failed test as `return out;` of the
record; one shared `goto end;` costs 3230. That repair and the inlined neighbour are on the repair list.

Failed experiments that would otherwise be repeated: an `if (!(x < lo) && ...)` range test written with `>=` and `<=` costs 1600 points
(`c.le.s; bc1f` for `c.lt.s; bc1t`). The duplicated block as one `static inline` helper called in both arms is 130, not 0.

What is controlled evidence and what is one function: the scores above are each one edit undone or added. One source file of one game.
