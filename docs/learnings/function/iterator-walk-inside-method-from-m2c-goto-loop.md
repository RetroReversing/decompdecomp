---
title: A list walk inside a larger method: m2c's sp10/sp18 goto loop is an iterator record for loop
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

A 76-instruction object method (an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`) that moves a panel, adds the same step to a u16 field of every node in a list, and calls a virtual method and
an unlink helper when the step reaches zero. The target stores the cursor at `0x10($sp)` and reads it back each pass,
and stores the end value to `0x18($sp)` in the loop exit branch's delay slot. m2c writes this as two scalar locals in a
`goto` loop.

The source change (app judge): the walk from `linked-list-unlink-all-iterator-class-for-each.md`,
`for (it.node = list.next; it.node != list_end(&list).node; it.node = it.node->next)` with
`typedef struct { Node *node; char dummy[0]; } Iter;` and an inline `end()`, in a plain typed rewrite (records for the
object, its list and the vtable entry `{s16 delta; s16 index; void (*pfn)(void *)}`; `abs()` of two differences in one
`?:`). Saved best 960 to 0 at the first compile.

Failed experiments that would otherwise be repeated: the same typed C under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32
-O1 -g` (the profile the nearest matched neighbours suggested) scores 2970; `prove_chain` with all families from the
960 best (400 of 805 children) found no step.

One function.
