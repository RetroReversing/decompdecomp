---
title: "`$v0` copied to a saved register after an if/else join is a whole call returned in each arm (KMC GCC 2.7.2)"
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What it looked like: a 90-instruction N64 wrapper (func_80059770). An `if`/`else` picks a value with a call in each arm,
then a getter is called five times and everything goes to one last call. m2c writes one value local, four
temporaries and one closing call. Tell-tale rows in the target:

- both arms leave the picked value in `$v0`, and the copy `move $s4, $v0` stands after the join, in the next `jal`'s slot;
- the function's parameter has a higher saved register (`$s5`) than the picked value (`$s4`);
- the last getter's `sll; sra` come after all four argument moves (`$a0` to `$a3`), just before the stack stores.

The source change: the whole nested call returned in each arm, with no local:
`if (c) { return f(A, g(x, 3), g(x, 4), ..); } else { return f(B, g(x, 3), g(x, 4), ..); }`. 490 -> 0 in one edit
(the app's judge). jump2 joins the two copies after allocation and scheduling, so:

- the join falls inside the copied code: the copy of `$v0` is already scheduled into the shared part;
- `$a2` and `$a3` are set twice in the function, so sched.c's birth preference for registers set once
  (priority `7f000001` in `passes.py --sched-verbose`) no longer moves their copies next to the call.

Failed experiments that would otherwise be repeated:

- the tail copied into both arms with the temporaries still shared: 1175, they become global; block-local `s32`
  temporaries in each arm are exact too, block-local `s16` ones 1970;
- a second local for the picked value (`t = v;`): 490, cse removes it. Setting `v` again before the last call
  keeps the copy (120) and fixes every register row, but not the order of the last `sll; sra`;
- a ternary, or an inline helper that returns the picked value: 490, the same instructions as the draft.

What is controlled evidence and what is one function: the exact match is one function. The repair is decomp-repair's
rule `picked_first_argument_nested_call_into_arms`, which reaches it from the m2c draft.
