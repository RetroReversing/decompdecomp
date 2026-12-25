---
title: IDO, a byte counter masked into a temporary and moved back (`andi $t2, $s1, 0xff; ..; move $s1, $t2`) is a `u8` counter under IDO 5.3 (2300 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 336-instruction N64 updater: nine loops alike, each over a pointer list inside one object with a byte count after it. An element that
is not NULL and is in use gets one virtual call, and a second one when the first returns 0. The project's profile is ido-7.1, and 47 attempts
under it stopped at 2300. The best is 2300 under ido-5.3 too, so comparing the best's scores does not find the compiler.

## The sign

    ido-5.3:  addiu $s1, $s1, 1 ; andi $t2, $s1, 0xff ; slt $at, $t2, $t3 ; bnez $at ; move $s1, $t2
    ido-7.1:  addiu $s1, $s1, 1 ; andi $s1, $s1, 0xff ; slt $at, $s1, $t1 ; bnel ..

Counted over every function of the game (an `andi rT, rS, 0xFF` or `0xFFFF` with rS another register and not an argument, then `move rS, rT` within
eight instructions): 70 matched functions have it, all on an ido-5.3 profile; of the 2273 matched on ido-7.1 none has it. 272 matched ido-5.3
functions lack it, so its absence says nothing.

## Source change and scores (exact judge, isolated; the app recorded 0)

`u8 i; for (i = 0; i < obj[N]; i++)`, the element read as `list[i]` at every use, the first call's result masked with `& 0xFF`: 0 under ido-5.3 and 4250
under ido-7.1. The same with a `u8` return for the first call and no mask: 1545 (the `andi` is missing).

Two other ways to the same bytes, all under ido-5.3:

- From the search's best (`if (n > 0) { i = 0; do { ..; i = i + 1; j = i & 0xFF; i = j; } while (j < n); }`, `s32` locals): the start before the guard
  alone 695, the step in one local alone 560, both 0 (decomp-repair `masked_step_copy_fold_start_before_guard`).
- From m2c's draft: 6300 -> 3100 -> 2160 by `copied_result_fold` and `copy_back_set`, then the element read again for each call with no object local, its
  address a subscript and `object + delta` in the call: 0 in one child (decomp-repair `m2c_element_object_virtual_call_reread`; the subscript alone 2115, the
  elements alone 45).

## Failed experiments

- The `u8` counter with the element as a byte sum, `*(void **)((s8 *)p + i * 4 + K)`: 7975, `$s1` and `$s2` exchanged; as `((void **)(p + K))[i]` 0. With an
  `s32` counter masked by hand both spellings are 0.
- C++ virtual calls under ido-7.1-ncc: 5115, the same as C there. Not every virtual call is a C++ file's.

## Scope

One function. The compiler difference is controlled (the same C under both); the count is one game's.
