---
title: IDO -O2 HUD drawer, seven loops over one counter, and a frame too large by m2c's temporaries
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-25
---

What the function looked like: 348 instructions (N64). Seven loops over pointer arrays of one record, sharing one
counter; each tests the element, calls a predicate on it, then a virtual method through the element's vtable (a
halfword delta and a function pointer) or a plain call. The saved best was 2365.

The source change, scored with `fast_judge.py` and then saved by the app's judge (0, byte-identical):

- Rewritten from the target with `for (i = 0; i < N; i++)` loops indexing the record's arrays, no element or vtable
  local, and `if ((mode == 0xC) ? 1 : 0)` for the condition the target materialises: 789.
- Two f32 locals set in the arms of the ifs and stored once after them: 28.
- Declarations in the order counter, env, fog, mode, x, y: 20. IDO gives every declared scalar a frame home, from the
  top in declaration order, also when it lives in a register.
- A callee whose result is not used declared `s32 f(void *)` instead of `void`: 0. With `void` IDO used `$v0` for the
  next value; the target has `$v1`, because the call still defines `$v0`.

The same from m2c's draft with library rules, one child a step: 22717, `m2c_shared_counter_cursor_loops_for` 660,
`m2c_virtual_call_object_member_reread` 10, `m2c_ido_unnamed_temps_frame_fold` 4, `ido_sp_declaration_order` 0.

Failed experiments that would otherwise be repeated:

- Taking m2c's temporaries out one at a time (or merging the seven cursors, or the address temporaries): each leaves
  the score at 10, because a stack row counts the same however far off it is. Only the frame size in the diff moves
  (0x98, 0x80, 0x70, 0x60, 0x58), so a greedy search never starts. Take them all out, then order the declarations.
- `delta + object` for the method's receiver leaves `addu $a0, $t4, $a1` with its operands swapped;
  `&object[delta]` gives the target's order.
- `m2c_element_object_virtual_call_reread` on this draft: 660 -> 1090.

What is controlled evidence and what is one function: the steps above are measured on this one function, each as a
single change. How far the unused-result and frame-home effects reach is not tested here.
