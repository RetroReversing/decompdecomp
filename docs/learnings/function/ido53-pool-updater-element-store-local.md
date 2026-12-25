---
title: IDO 5.3 -O2, a store through a pool element read again goes through a local (`lw $v0, K($s0); sh $zero, M($v0)`), sixteen pool loops from m2c's draft (8810 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 424-instruction N64 updater: sixteen loops alike, each over a pointer pool with a byte count after it. An element that is not NULL and is in
use gets one call; when that returns 0 its in-use field is cleared. The project's profile is ido-7.1, with a saved best of 3745; the masked
counter moved back from a temporary (`andi $t0, $s1, 0xFF; ..; or $s1, $t0, $zero`, ido53-list-updater-u8-counter-and-element-reread) named ido-5.3.

## Source change and scores (exact judge, isolated, all under ido-5.3)

    for (i = 0; i < *(u8 *)(p + N); i++) {
        obj = ((u8 **)(p + K))[i];
        if (obj != NULL && obj[M + 1] != 0 && (f(obj, ..) & 0xFF) == 0) {
            q = ((u8 **)(p + K))[i];
            *(s16 *)(q + M) = 0;
        }
    }

- 0 with that. The clear written in one statement, `*(s16 *)(((u8 **)(p + K))[i] + M) = 0;`: 2125, since IDO puts an unnamed base in a `$tN` and
  a local in `$v0`, and every later temporary moves on by one.
- `for`, `while` and a guarded `do`/`while` give the same code here.
- A float field handed to a callee whose matched C takes a word: read as `*(s32 *)`; as `f32` it is converted (`lwc1; trunc.w.s; mfc1`), 545.

From m2c's draft: `copied_result_fold` twice 8810 -> 5650 -> 2130, `element_store_through_local` 625, `m2c_bitwise_float_member_reinterpret` 80,
`byte_row_product_subscript_base_first` 0. The second and third took m2c's spelling only from decomp-repair #5678 on.

## Failed experiments

- One local for the tested element and the one stored through: 12930 (it lives across the call, so the counter and the pointer change registers).
- The element as a byte sum, `*(u8 **)(p + i * 4 + K)`: 3220 at best.

## Scope

One function; the spellings were compared under one compiler with everything else equal.
