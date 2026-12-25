---
title: IDO's cfe evaluates an expression's last subscripted load first; named members keep the written order of a matrix row sum
kind: finding
compiler: ido-7.1 / ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: [m2c_ido_projection_stages_named_members, goto_to_label_after_own_block, ido_byte_flag_one_store_unsigned]
---

What the function (or case) looked like and the exact compiler and flags:

`aero-fighters-assaul/projectTargetIcon` (N64, 401 instructions): a point through a 4x4 float matrix, three quotients,
the view test, then a 32-entry jump table. Written by hand from the target it scored 185 with only float registers
left, all in the four row sums `x * m[0] + y * m[4] + z * m[8] + m[12]`: the target ends each in
`add.s $f2, $f18, $f6` (sum, then `m[12]`), the C gave `add.s $f2, $f6, $f18`.

The next function of the file, `projectNodeToScreen`, has the same four sums and is matched with subscripts, but under
`ido-7.1-ncc`: the C++ front end keeps the written order. It is no help here, because `ncc` writes this `switch` as a
chain of 32 `beq` (14411), and the target has a jump table. So: C, and a spelling that keeps the order.

What cfe does, read from its u-code (`cfe ... > out.u`, the pass run alone; the same source through `edgcpfe` for
comparison). It walks down the left side of the expression and swaps `+` or `*` where the right operand holds a
subscripted load, or is a load beside a plain local:

| last term and factors | order cfe hands on |
| --- | --- |
| `m[12]`, `*(m + 12)`, `m[3][0]`, `m->m[3][0]`, a byte offset or `M2C_FIELD` | `m[12]`, then the three products |
| a named member, `m->wx` | the sum in written order, but the first product as `m->xx * x` |
| named members and `(f32) x * m->xx` first | exactly as written |

The source change, and the measured result before and after (scores, the judge used):

Standalone judge, the same under `ido-7.1` and `ido-5.3`; the match was submitted to the app under `ido-7.1`.

- the matrix as a record of sixteen named floats: 185 -> 265 (the sums right, the first products turned round);
- with the first product's coordinate cast to its own type, `(f32) x * m->xx + y * m->yx + z * m->zx + m->wx`: 0.

From m2c's untouched draft (9631) decomp-repair's rules (#5829) reach 0 with no hand edit. The projection step is worth
9631 -> 5850, and takes the draft of `projectNodeToScreen` to 0 under `ido-7.1-ncc` (from 2578). Two more steps, measured
on a draft with the projection already fixed:

- `goto block_21;` in a nested `if` whose blocks all close just before `block_21:`, dropped with the label:
  2736 -> 1170. The label alone keeps values from staying in registers across it.
- `M2C_FIELD(p, s8 *, 0x74) = 1;` stored through `u8 *`: 1170 -> 0. With the signed store its 1 is the same constant as
  the 1 of `if (v == 1)`, which then sits in a register (`addiu $a1, $zero, 1`) instead of `$at`.

Failed experiments that would otherwise be repeated:

With subscripts, all 185 or worse: parentheses, casts of the sum or of `m[12]`, `*&m[12]`, a comma, `? :`, `+ 0.0f`,
`* 1.0f`, a zero-started sum, `m[12]` written first, `+=` for the last term, a local for the sum or for `m[12]`,
`const`/`volatile`/`register` on the pointer, the result in a struct member or array, and the flags `-g3`, `-cckr`,
`-float`, `-ansi`, `-xansi`, `-O3`. `.. - (-1.0f) * m[12]` gives the target's registers but a real multiply.

What is controlled evidence and what is one function:

The table is controlled: one-statement snippets through one install's `cfe` and `edgcpfe`. The scores are one function.
When a sum's last operands are the other way round in C and right under `ncc`, try named members before changing profile.
