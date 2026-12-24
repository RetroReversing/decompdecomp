---
title: two-byte record equality keeps both addresses in registers (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 28-instruction leaf-after-one-call function of an N64 game copies a two-byte record from a global to the stack, then
compares it with the same record at offset 0x1680 of a big global. The target takes the stack copy's address into a
register, and builds the second record's address as `lui/addiu` of the big global, then `addiu +0x1680`, reading
`0x1680(base)`. Flags: `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The function had been
recorded under a KMC GCC 2.7.2 profile, which never reached it (best 1672).

The source change, and the measured result before and after (scores, the judge used):
App judge. Field-by-field copy into a local record, `s = &big;`, then two local pointers `x = &copy; y = &s->rec;`
and `return x->a == y->a && x->b == y->b;` (a `static inline` helper taking both pointers gives the same code): 0.
Without the held `s` (`&big.rec` directly): 660. Without the two record pointers (`copy.a == s->rec.a && ...`): 920.

Failed experiments that would otherwise be repeated:
A whole struct assignment of the record loads with `lb`, not `lbu`; passing the record by value to an inline helper
does the same. Comparing through a separately named symbol at the second record's address folds the offset.

What is controlled evidence and what is one function:
One function. The two effects were measured separately on it. The rules `member_address_through_held_base` and
`record_pair_equality_through_pointers` of decomp-repair carry them.
