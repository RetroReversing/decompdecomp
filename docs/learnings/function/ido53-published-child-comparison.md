---
title: IDO 5.3 forwards a published child pointer into a halfword comparison
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 77-instruction state update publishes its child pointer to a global
slot and compares the child's halfword with the owner's selection.
If the values differ, it masks the child field, copies it back to the
owner, and resets a timer. The target forwards the stored child pointer
to the halfword comparison and masked store, then reloads the slot after
that store.

Using one child record type and reading the comparison operand through
the global slot scored 5. In an otherwise identical typed candidate,
repeating the owner's link expression in the comparison scored 845.
Reading the child through the owner's link in the masked store instead
scored 945. The live saved draft before these comparisons scored 110.

The 5-point typed candidate had one equality branch with its input
registers exchanged. Swapping the unsigned comparison operands gave a
linked byte match at score 0. The existing `comparison_operand_order`
family generated this last change. Staging the child halfword in a
word-sized local scored 15, and a halfword-sized local scored 35. An
in-place compound mask tied the 5-point form.

These comparisons use one function and one compiler profile. The
unsigned timer subtraction and signed branch were checked against the
target's `subu` and signed test.
