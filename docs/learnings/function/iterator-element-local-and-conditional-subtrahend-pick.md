---
title: A list walk's element held in a body local, and a conditional subtrahend picked into a local first (973 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

An 89-instruction object method (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`) that moves every node of a list towards a height by a time-scaled step, then calls a virtual method when
none moved. A matched method of the same class gave the records, the iterator walk
(`iterator-walk-inside-method-from-m2c-goto-loop.md`) and the vtable call.

The source changes (app judge), from a typed rewrite at 973:

1. `node = it.node;` at the top of the body and every later access through `node`: 973 to 585. Alone on the final
   source this is the difference between 723 and 0.
2. `remain = node->y - ((node == p->selected) ? 0x1A : p->target);` written as
   `goal = (node == p->selected) ? 0x1A : p->target; remain = node->y - goal;` (a block local works too): 585 to 0.
   Without it GCC subtracts the constant inside the arm (`addiu rD, x, -0x1A`). Alone: 973 to 723. decomp-repair rule
   `ternary_difference_operand_pick_local`.

Failed experiments that would otherwise be repeated: the saved `-O2` best was 1016 and its plain and clean-rewrite
forms the same; `prove_chain` with all families stopped at 825 from the 973 source, found nothing from the 585 source
and reached 600 from the 723 source.

What is controlled evidence and what is one function: one function.
