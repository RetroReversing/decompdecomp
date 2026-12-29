---
title: SN GCC 2.8.1 inlined dispatch helper copy, sorted list walk and typed row loops
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
evidence: observation
date: 2026-12-29
---

Three functions of one N64 game, each matched in a session with the app's judge.

- A resource-table flush (63 instructions, `-mfp64`): the target holds a `static __inline__` dispatch helper. Its
  `move $s1,$s0` needs the helper to copy its data parameter into a local (`s32 d = data;`); passing the parameter on
  scores 425, the copy 0. The saved C also had the handler-flag test inverted.
- A sorted free-list insert (79 instructions, `-mfp64`): the walk is `while (cur != 0)`, not `while (1)`
  (180 -> 10, rule `endless_list_walk_while_cursor`), with `block->prevInMem->nextInMem` reread from the member and the
  allocator's result assigned back to `block` before the inlined bin insert. `for (;;)` with the step in the header
  scored 1270 and a goto loop 750.
- A matrix renormalise (80 instructions, `-mfp32`, a per-function profile): a byte cursor stepped by 4 beside a
  counter is the array subscripted by the counter (1750 -> 0, rule `byte_cursor_beside_counter_word_subscript`), with
  `1.0f` literals where the saved C read the pool word at its address.

What is controlled evidence and what is one function: each number is one function.
