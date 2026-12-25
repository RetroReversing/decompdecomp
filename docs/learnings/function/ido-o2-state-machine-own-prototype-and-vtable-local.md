---
title: IDO -O2 object state machine stuck in the thousands: draft again with the function's own prototype; the method table alone in a local takes $v0
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [homed_parameter_argument_restored, zero_second_argument_restored, minus_one_word_test_0xffff, vtable_word_table_object_reread, stepped_narrow_member_tested_back, stack_arguments_zero_constant_exchanged]
---

What the function (or case) looked like and the exact compiler and flags:

A 202-instruction N64 object state machine (Aero Fighters Assault, `ido-7.1 -O2 -mips2 ...`): a six-case `switch` on a
halfword member, two virtual calls, a clamp and a wrapped byte counter. The saved best had stayed at 2766 (2221 on the
older scale): the cases grouped wrongly, a `goto` into an `else`, call arguments missing, method table offsets one
word off. Exact at 0 in the app, no profile change.

The source change, and the measured result before and after (scores, the judge used):

Written from the target with the callees' matched prototypes: 320 (first compile), 50, 0. Each step undone alone in the
matched C (the app's exact judge):

- The caller's second parameter, an `f32`, left out of three calls: 510. The target reloads it from its home
  (`lw $a1, 0x34($sp)`); m2c drops it without a prototype.
- The table entry's address in a pointer (`e = vt + K; e->fn(o + e->adj, ..)`): an extra `addiu` a call, 320 for both.
- The trailing `0` left out of a call (`or $a1, $zero, $zero` above its guard): 190.
- `!= -1` for `!= 0xFFFF` (the target has `ori $at, $zero, 0xFFFF`): 200.
- `s16 temp = p->state; switch (temp - 1)`: 225; `switch (p->state)` and `switch (p->state - 1)` are both exact.
- Object and method table both in locals, or neither: 50 (the object gets `$v0`). Only the table in a local and the object
  read again in the call, `vt = p->obj->vt; vt[..].fn(vt[..].adj + (s32) p->obj, ..)`: 0. A `do { o = p->obj; } while (0);`
  fence on the object's local is exact too, but is scaffolding.
- `adj + (s32) p->obj`, not `(u8 *) p->obj + adj`, for the `addu`'s operand order.
- `t = F + 1; F = t; if ((t & 0xFF) == 4)` for `F++; if (F == 4)`: 15.

m2c's own draft is far closer than the saved best once it is given `void f(void *, f32, f32)`: 255, all 51 rows
registers, and the library goes 155, 65, 40, 15 from there (`call_argument_temp_inline`, `field_transfer_readback`,
`local_read_fence` twice), then 0 with `stepped_narrow_member_tested_back`. Without that prototype m2c invents an `f32 arg0`,
because the target keeps a 1.0f in `$f12`, and the object pointer becomes a float. So on a best in the thousands, `redraft`
with the function's own prototype (its matched caller's argument types) before any tuning.

The rules are RetroReversing/decomp-repair#5588; five of them take the old best from 2766 to 1650.

Failed experiments that would otherwise be repeated:

- Operand order alone (`adj + obj` as an integer or a pointer sum), both pointers in block locals: 50 each.
- `stepped_narrow_member_tested_back` on the untouched draft changes nothing (255); it pays off last.
- `prove_chain.py --families all` from the draft stops at its 400-variant cap at 40; name the families.

What is controlled evidence and what is one function:

Each row is one change from the match, so controlled on this function. That the table's local is coloured before the
shared object read is a hypothesis from the registers (also seen in `ido_vtable_inline_obj_local_vt`'s case), not read in uopt.
