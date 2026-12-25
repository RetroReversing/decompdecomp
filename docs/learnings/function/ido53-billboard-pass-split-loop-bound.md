---
title: IDO -O2, a record loop whose bound product is computed on every continue path, and its shift again at the foot (6307 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 150-instruction N64 pass over a pool of 0x78-byte billboard records: skip the hidden ones, those out of range and those outside the view, turn the
rest to the camera, queue them. The project's profile is ido-7.1; the saved best stayed at 2881 (2861 under ido-5.3).

## The sign

The count times the record size sits on every path to the loop's test, its last shift in the branches' slots:

    sll $v0, $v1, 4 ; subu $v0, $v0, $v1 ; ... ; b L ; sll $v0, $v0, 3      (once an arm)
    L: addiu $s2, $s2, 0x78 ; slt $at, $s2, $v0

m2c keeps the half product in a local set in every arm (`b = N * 0xF;`) and tests `o < (b * 8)`. The source is a plain counted loop,
`for (i = 0; i < N; i++) { p = &G[i]; if (..) { continue; } .. }`, with the global count in the test.

## Source change and scores (exact judge)

Typed C from the target: 325 on the first compile under ido-5.3 (350 under ido-7.1, 345 under ido-7.1-ncc), then

- the scaled pair in locals of its own (`ny = dy * scale; nx = dx * scale;`) instead of `dx *= scale;`: 35
- the squared length written out in both square root calls (`f(dx * dx + dy * dy + dz * dz)`, later `f(dx * dx + dy * dy)`), no local for the shared
  sum: 30 (the local turns the last `add.s` operands round)
- `nx` before `ny`: 0. The same source is 25 under ido-7.1: the loop's `lw` of the pool pointer takes `$t7` where the target and 5.3 skip to `$t8`.

From m2c's untouched draft (ido-5.3), all by the library: 6307 -> 160 `m2c_split_bound_offset_loop_for` (new, decomp-repair #5773) -> 50
`m2c_unknown_return_callees_void` -> 20 `statement_slide` -> 15 `single_use_inline` -> 0 `condition_read_reread`.
The loop rule alone takes a 64-instruction sprite pool drawer's draft from 4767 to 0 (under ido-7.1 and ido-5.3 alike) and a 242-instruction entity
pass from 15707 to 12126.

## Failed experiments

- Without the callee declared `void`, the count and its product move to `$a1`/`$v1` everywhere: 110 on the otherwise exact draft.
- `ny` before `nx`, or `nx` held in the length's local: 30 (`$f0` and `$f2` exchanged). `scale * dx` for `dx * scale`: 10.
- The record as a cast subscript on a word global (`&((Rec *) G)[i]`) instead of `i * 0x78 + G`: one more `addu` turned round (5).

## Scope

Three functions of one game have the split bound among 2,212 stored drafts.
