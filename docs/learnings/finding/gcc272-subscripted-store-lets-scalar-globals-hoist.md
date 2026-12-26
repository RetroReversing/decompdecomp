---
title: A store through *p keeps scalar globals loaded inside the loop; through p[i] or p->m they hoist
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A loop over a halfword list reads each element, tests it against two word globals (a grid's width and height) and updates it in place. The
target loads both globals once above the loop, with `width - 2` and `height - 2` beside them; the C with a walked pointer loads the height
again inside the loop. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, a 181-instruction N64 function.

Only the spelling of the element changed, isolated judge:

- `*pt` with `pt++` in the `for`: 3100
- `pt[0]` with `pt++`: 3100
- `pt[i]`, no `pt++`: 0
- `*(pt + i)`, no `pt++`: 0
- `pt->v` with `pt++`, the element a one-member record: 0

GCC 2.7.2 marks a memory reference as part of an aggregate when it is a subscript, a member or a pointer plus an index, and then takes a store
to it at a varying address as unable to change a plain scalar at a fixed one. A bare `*p` has no such mark, so the store may change the global
and the loop pass leaves its load where it is. (That is the reading of the compiler's alias rule; the scores above are what was measured.)
`pt[0]` folds to `*pt`. The loop pass makes the walked pointer from `pt[i]` itself, so the target's `addiu $a1, $a1, 0x2` is no sign of a pointer
in the C. A byte store is the exception: it may alias everything, and globals are read again after it.

The reverse sign: a member of a global record (`Grid.cells`) is loaded again after each store here, while the plain scalars are not.

decomp-repair rule `counted_loop_pointer_stores_subscript` (#6745) makes the change: 3100 -> 0 here, and 4405 -> 3650 from the earlier saved best.
One function; not tried under other GCC versions.
