---
title: IDO 5.3 rematerializes a positive halfword constant across signed and unsigned stores
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
families: [ido_narrow_const_store_sign_split]
---

A 90-instruction N64 view-state routine stored the literal `2` several
times with signed halfword lvalues. The compiler reused an earlier immediate
register for the final store. The target loaded `2` again at that store,
and the different register assignment affected 25 later operands.

Changing just the final store to use a `u16` lvalue preserved its halfword
value and reproduced the second immediate load. The existing
`ido_narrow_const_store_sign_split` family generated this edit and was
measured at **225 → 0** with the original compiler and flags. A typed
view and verified formatting and callback prototypes still scored **225**
when the last store stayed signed. All three variants that combined the
unsigned store with those declaration changes scored **0**. The running
app verified one of the typed variants byte for byte.

This is a controlled signedness change on one function. It extends the
same observed code generation pattern to IDO 5.3 and equal-width stores,
alongside the [IDO 7.1 NCC case](../finding/ido-narrow-const-store-sign-split.md)
with a byte store and a halfword store.
