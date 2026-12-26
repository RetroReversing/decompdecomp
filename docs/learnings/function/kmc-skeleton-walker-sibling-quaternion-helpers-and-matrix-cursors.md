---
title: A recursive skeleton walker, typed from its siblings' quaternion helpers: a matrix scaled through two cursors, a point transformed a column at a time, a narrow index held in a word (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 630-instruction N64 function walks a bone tree: a joint's rotation from a callee, two more rotations, the matrix, a scaled
copy given to `guMtxF2L`, then itself for the child and the sibling, and a bounding box at the leaves. The saved best was
m2c's draft (28985). Byte-identical in the app, with no change of compiler or flags.

Two matched neighbours had the file's helpers written out (`q->w = cos(half)`, `Quat q = *out; out->w = c * q.w - s * q.x;`), so
the rotations, the matrix and the frame's order were right at the first typed compile: 2092, then 585, 330, 0. What was left:

- **The matrix copied with a scale steps two pointers**, `*d++ = *s++ * k;`, and goes on with `d` for the translation row.
  The sign is the address of element [3][0] formed in each arm (`addiu $v0, $sp, 0xb8`) and `addiu $v0, $v0, 4` between the
  row's stores. With subscripts 1522.
- **The point's three sums are built a column at a time**: `x = m00 * v.x; y = m01 * v.x; z = m02 * v.x; x += m10 * v.y; ..`. The
  target multiplies the whole first column before the second. One statement a row 772.
- **`andi $v1, $s3, 0xffff` above a flag's test, with the call's other argument set last**: the `u16` index goes into an `s32`
  local and the slot's address into a local before the call: `n = i; t = base + (flag ? n + 22 : n); f(out, t);`. Written in
  the call 585, the index local alone 330, the address local alone 620.
- The bone's two members are read as `bones[i].child`, `bones[i].next`, not through a pointer local (545;
  decomp-repair `pointer_load_inline` finds it).
- `x = y = 0.0f` chained; as two statements 600 (`sw $zero` for `mtc1; swc1`).
- The second matrix is declared in the block that fills it: the inlined helpers' `Quat q` takes the slot below it.

From m2c's draft:

- `(s16) (s32) f` is two conversions for this compiler and `(s16) f` one: the inner cast dropped at twelve stores 1860 -> 60
  (rule `m2c_float_to_signed_narrow_direct`).
- m2c wrote the recursive calls and the call after the matrix with the leftovers of `$f12`/`$f14` as arguments: 28985 -> 25880 (rule
  `m2c_leftover_float_registers_as_pointer_arguments`).
- With the frame's 41 floats typed and the formulas written back by hand (2437, not a library step yet), the rules reach 58: the
  cast 987, `narrow_index_ternary_slot_local` 158, `reload_temp_inline` 98, `vector_update_stores_member_order` 58.

Failed experiments: typing the frame alone, with m2c's temporaries kept in the scheduler's order, stops at 9370. The flag's
choice as two calls 1130, as an `if` that sets the pointer 830. A row of the matrix as a subscript of a two-dimensional
slot table, `&T[flag != 0][i]`, 1140.

One function; the scores of single edits are the finished source with that edit undone, in the isolated judge. The rules are
decomp-repair #7377 and #7388, where they were also tried on saved drafts of other games.
