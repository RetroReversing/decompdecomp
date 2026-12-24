---
title: A menu switch's saved-best rows: a global passed by address, a symbol named again in call arguments, an invented store and a reused count local (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 189-instruction menu builder of an N64 game: nested `if`s and a `switch` that format text rows with calls, then one
layout call with the row count. The saved best scored 970 with the flags above.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, in order from the saved best:

1. `layout(x, entries, n)` passed a scalar global's value; the target has `addiu $a1, $a1, %lo(entries)` and no load:
   `&entries` (970 -> 515).
2. A local `s = state;` was passed to every call; the target builds `%hi(state)` into `$a0` again in one arm: name the
   symbol in every call argument (515 -> 215; GCC shares the address again elsewhere).
3. A store a search had invented (`((View *) &state)->field = 1;`) at an offset the target never stores: removed
   (215 -> 15).
4. The count local also held a lookup's pointer result through a `(u32)` cast inside `do { } while (0)` wrappers: its
   own `u8 *` local, wrappers dropped (15 -> 0).

A typed rewrite written from the assembly (direct `selectText + 0x20` arguments, a `stream` pointer local passed to both
calls, a boolean local for `p[0] == 0 && p[1] == 0`) was 0 at the third try.

Failed experiments that would otherwise be repeated:

Writing the two-byte test straight in the `if` scored 895: the boolean local is needed. A `char *buf = text;` local per
arm for the row buffer scored 275 (`lui $v0; addiu $s0, $v0` where the target has `lui $s0; addiu $s0, $s0`): pass
`text + K` to each call.

What is controlled evidence and what is one function:

One function. Each step is a decomp-repair rule (#5399): `call_argument_global_address_taken`,
`pointer_local_call_arguments_by_symbol`, `field_view_store_absent_in_target_drop`, `cast_pointer_result_own_local`.
