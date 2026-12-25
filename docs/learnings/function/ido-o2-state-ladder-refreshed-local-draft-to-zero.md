---
title: IDO -O2, a state field tested in a row of ifs was one s32 local read again at each block's end, and a call argument in a local keeps the parameter in $a0 (m2c draft to 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: ido_state_ladder_refreshed_local, ido_first_call_field_argument_local, unset_result_assigned_from_call, vtable_unprototyped_float_zero_arg, member_self_update_compound, m2c_frame_address_word_parameter_pointer, m2c_passed_matrix_translation_words, field_pointer_local_read_again, ido_sp_frame_gaps
---

What the function (or case) looked like and the exact compiler and flags:

A 264-instruction N64 update of a boss approach: a distance and a bearing call, then five `if`s in a row on one `s16`
state field, with virtual calls, a frame matrix and an animation call in the arms. Judged exact under `ido-7.1` and
`ido-5.3` (same flags), 15 under `ido-7.1-ncc`. The saved best had stood at 2944 through eight earlier sessions, which all
worked on the frame.

The source change, and the measured result before and after (scores, the judge used):

Typed C written from the target scored 1459, then (`fast_judge.py`, confirmed by the app):

- **`lh $v0, K($s0)` before the first test's `c.lt.s`, read again as the last thing of each block, where ours has two loads
  in the branches:** the state is a local, `state = p->state; if (d < 1700.0f && state == 0) { ..; state = p->state; } if (state ==
  1) { ..; state = p->state; } ..`. The refresh belongs in every block that a further test follows: read only in front there is
  a copy (`move $v1, $v0`), and refreshed in one or two blocks a copy in each (205, 320, 425, then 0 with all of them). An
  `s16` local adds `sll`/`sra`.
- **`sw $ra` before `sw $s0`, `or $s0, $a0, $zero` right above the first `jal` and `lw $a1, K($a0)` in its slot, where ours copies
  the parameter first:** the call's field argument is read into a local on its own line, `t = p->target; d = f(p, t);`
  (1085 -> 1000). An unread local, a copy of the parameter, or another prototype changes nothing.
- A nested call `g(K, h(p, x))` whose result goes in a local first (`b = h(p, x); g(K, b);`) takes 8 bytes off the frame.
- `$a2` holding the vtable pointer at a virtual call: with the pointer passed as a third argument, as m2c wrote it, it is `$a2`;
  without it `$v0` (45, nine register rows).
- `x = x + a * b` on a float field exchanges the sum's operands; `x += a * b` is right (20 -> 0).
- A constant one unit in the last place off a round one (0.022) is the compiler's own folding: `0.66f / 30.0f`.

From m2c's untouched draft the library now gets there alone: 5458 -> 3958 -> 2718 -> 1916 -> 1192 -> 534 -> 139 -> 54 -> 20 -> 0, the nine
families above in the order state local, matrix words, float zero, call results, frame address, vtable pointer, first
argument, frame gaps, compound sum.

Failed experiments that would otherwise be repeated:

- The conditions nested, exchanged or negated, `s16` and `u16` state, a dead read of the state in front: the load is not
  moved (1085), or the tests change order (508).
- An `Obj *self = arg0;` copy anywhere: uopt propagates it away.
- Pad arrays for the frame: the missing words were the locals above.

What is controlled evidence and what is one function:

One function. The refresh in every block, the argument local and the compound sum were each undone alone and scored.
Why the extra reference keeps the parameter in `$a0` in the entry block is a reading of the output, not of uopt's source.
The third argument of the virtual calls is inferred from the register, not from a matched callee.
