---
title: IDO -O2, an N64 stage set-up full of virtual calls - one saved vtable local, float arguments m2c passes as words, constants first in a product
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 257-instruction stage set-up (`func_80296310`, aero-fighters-assaul): a five-case jump table, a loop placing eight units on a circle, and six
C++ virtual calls (`lw $s0, 0x2BF8($s1); lh $t8, 0x110($s0); lw $t9, 0x114($s0); addu $a0, $t8, $s1; jalr $t9`). 82 attempts stood at 2562.
IDO 5.3 and 7.1 give the same bytes for it, and none of the signs of 5.3 shows; the project's 7.1 profile was kept.

By hand, typed C from the target (records for the stage and its parts, `f32` prototypes, `for (i = 0; i < 8; i++)`, `units[i]` at every use): 52 at the
first compile. Then:

| edit | score |
|---|---|
| typed rewrite, one `vt` local for every virtual call | 52 |
| a block-local `vt` for each call instead | 568 |
| four more words of locals (here three unread ones stood in) | 40 |
| `deg = 45.0f; deg *= i; deg += 22.5f; angle = 0.0174533f; angle *= deg;` | 0 |
| the words as `path`, `metgov` and `boss` pointers, no pad | 0 |

- **`lw $s0` for a vtable pointer that no call outlives** is one local set again for each virtual call: its web crosses the calls between them, so
  uopt gives it a saved register. With a local (or a block) each, every one is `$v0` or `$v1` and the function saves one register less.
- **A literal comes second in IDO's float product however it is written** (`K * x`, `x * K`, a cast, a sum in front: all the same bytes). `v = K; v *= x;`
  loads it first. For one that is an `extern f32 D;` in a draft, `x * (&D)[0]` does the same.
- **`mfc1 $a1, $fs3` with `$fs3` zero** is a `0.0f` for an `f32` parameter, shared with the function's other zeros.
- **`G = f() > 0.5f;`** gives `or $t0, $zero, $zero; c.lt.s; bc1f; addiu $t0, $zero, 1; sb $t0`; m2c's flag local (`v = 0; if (..) { v = 1; } G = v;`) with its
  first store above the call lands in a saved register.
- **A local set from a call and passed straight to the next one has no frame home** (`sky = g(); h(sky, ..)` left the frame as it was); a pointer
  several calls take (`path = s->path; f(path); g(path);`) has one word, so three of those sized the frame.

The library alone, from m2c's untouched draft (`prove_chain.py --combine 10`, decomp-repair #5758):

| step | score |
|---|---|
| draft | 2854 |
| one local for the vtable pointers (`ido_virtual_calls_vtable_saved_local`) | 1922 |
| a callee's word arguments that are floats, a zero and bit patterns (`m2c_float_words_zero_and_literals_one_callee`) | 1281 |
| `m2c_shared_zero_last_argument_float` | 871 |
| a `void` callee's result stored in a member and read again (`unset_result_assigned_from_call`) | 552 |
| `G = f() > K;` (`ido_comparison_flag_stored_direct`) | 237 |
| `target_call_arity` | 67 |
| the pool constant times a sum as `(..) * (&D)[0]` (`ido_float_extern_factor_first_element`) | 27 |
| `m2c_switch_byte_field_local_inline` | 5 |
| the matrix at the frame's top declared first (`m2c_frame_top_matrix_declared_first`: 12 alone) with `float_local_merge` | 0 |
