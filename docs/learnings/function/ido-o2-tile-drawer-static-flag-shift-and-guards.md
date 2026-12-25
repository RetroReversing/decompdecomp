---
title: "IDO -O2: a tile drawer's flag as a function static, its tile number shifted before the loop, and guards as continue"
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 230-instruction N64 function that draws the objects of one map tile: a `for` loop over 16-byte records, a level of detail picked
by a call in both arms of an `if`, and a push onto a global display list with a print-once overflow warning. The project's
default is ido-7.1. The target narrows an `s16` through a temporary and moves it back (`sll $fp, $v1, 16; sra $t0, $fp, 16;
move $fp, $t0`), which is ido-5.3's.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`; the app records 0. From the untouched m2c draft, one decomp-repair rule a step (decomp-repair #5784):

| step | rule | score |
|---|---|---|
| draft under this profile | | 5415 |
| `t = v = f(..);` in both arms with `t` a `u8` (an `andi $s2, $v0, 0xff` in each arm, the raw `$v0` compared after) | `m2c_arm_results_masked_after_join_u8_chain` | 3485 |
| guarded `do`/`while (v != copy of n)` as `for` | `m2c_ido_guarded_ne_do_while_for` | 3089 |
| the four tests nested at the loop's tail as `continue` guards | `loop_nested_tail_guards_continue` | 2337 |
| `(&T)[n] = v;` for m2c's `*(&T + (n * 4)) = v;` | `scaled_address_store_subscript` | 2057 |
| `((s32 *) p)[i]` for `*(s32 *)(p + (i * 4))` | `m2c_pointer_table_sum_subscript` | 1993 |
| `t <<= 12;` before the loop, not `(t << 12)` in it (`sll $t9, $s7, 12; or $s7, $t9, $zero`) | `loop_shifted_field_scaled_before_for` | 1956 |
| the warning flag as a `static` inside the function | `loop_global_as_function_local_static` | 122 |
| three of m2c's temporaries read in place | `field_pointer_local_read_again` | 84, 34, 26 |
| the locals in the target's frame order, and one unread word | by hand | 0 |

The order matters: the static flag before the shift is worse (1993 -> 2890), after it 1956 -> 122.

Failed experiments that would otherwise be repeated:

On typed C where only the flag was wrong (2042; 465 with the static):

- the flag as a file-scope `static`, defined in the file, `u32`, an array or a record member: 2042, unchanged. `volatile` 2192,
  `s8` 2142, stored as a float 2232, cleared before the print 2252, held in a local 2108;
- 96 combinations of the guards' shapes with the flag still an `extern`: none below 2042.

On otherwise exact C, the order of the reads before the loop: the count read before the record pointer 0, the scale first 120, any
other order tried 415.

What is controlled evidence and what is one function:

One function; each score is one edit on the state before it. That uopt ranks an extern's address (two uses in a loop) above the
variables, and that a function-scope static is not a candidate for the hoist, is a reading of the output: IDO has no source
here. The match has a spare `s32` copy of two values (a turn count and the level of detail), which may not be the original's names.
