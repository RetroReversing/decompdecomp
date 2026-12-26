---
title: Three halfwords converted and stored in three globals are an inlined vector setter (KMC GCC)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 374-instruction N64 menu loop (saved best 9233). Written from the target with typed records and two nested `while (1)`
loops, the first compile judged 585, and 300 with a nested call argument left in its call.

The rows left were `D_A = p->x; D_B = p->y; D_C = p->z;` followed by the next vector's `0, p->w, 0`: the target loads the three
halfwords first and the fourth only after the third store. The source was a setter, inlined, that takes the three values and
stores them through a record: 0 with `s32` or `f32` parameters, 1970 with `s16`. With plain globals in the setter: 300. With
record members and no setter: 1170. A block with three `s32` locals and member stores for the first triple alone is also 0.
GCC 2.7.2's scheduler takes a store to a plain global as independent of a load through a pointer to a record, and a member
store as dependent.

The fade in the same function, `(u8) (v / 2)` for an `s16`, comes out with `srl 1`, not `sra 1`, because only the low byte is kept.

decomp-repair: `converted_global_triple_staged_word_locals` (300 -> 0), `halved_halfword_low_byte_signed_quotient`
(m2c's draft 9718 -> 8353). One function, no controlled test.
