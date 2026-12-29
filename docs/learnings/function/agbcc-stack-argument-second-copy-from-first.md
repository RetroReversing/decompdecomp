---
title: agbcc: a stack argument kept in a high register and in a stack slot is two locals, the second set from the first
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 96-instruction span drawer (The Land Before Time, GBA, sub_0800E47C) that splits a span at a layer's edge and calls one
of two routines through a function pointer for each piece. Its saved best stood at 1553.

The target loads two stack arguments once each and keeps both twice: `ldr r0, [sp, #0x40]; mov r9, r0; movs r7, #0;
mov r1, r9; str r1, [sp, #0x10]`. m2c drafts one copy and the parameter itself (`sp10 = arg6;`, `f(.., arg6)`,
`f(.., sp10)`), and agbcc then keeps no first copy. The source had a set of locals for each piece, the second set from the
first: `f1 = arg6; w2 = 0; f2 = f1; h1 = arg4; src2 = arg3; h2 = h1;` (draft 3021 -> 965 with that edit alone).

The rest: the function pointer picked in both arms (`?:` or `if`/`else`; a default that is then overridden scores 1050),
no local copies of the register parameters, and the layer's width read as a member at each use. All together 0 at the first
compile of a typed rewrite; old_agbcc gives 75.

decomp-repair #7911's rule makes the second-copy edit; from its child the older families (`default_into_else`,
`product_inline`, `allocation_lever`) reach 0. Dropping the parameter copies without it scores 3026: worse alone.
