---
title: two pool words added up to a RAM address are a record and a far member, not the literal address
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A GBA function of 220 instructions stores a halfword with `ldr r1, =0x03002BA0; ..; ldr r3, =0x00000892; adds r1, r1, r3;
strh r0, [r1]`. The draft wrote the sum, `*(s16 *)0x03003432 = v;`, which is one pool word and one `ldr`.

**The rule.** agbcc folds a literal address with its offset into one pool word. The address of a symbol stays apart from a
member's offset that a store can't reach (0x892 here), so the two words and the `adds` name the record and the member:
`extern struct { u8 before[0x892]; u16 v892; } D_03002BA0; D_03002BA0.v892 = v;`. The missing instructions also move
every later pool word, so one such address costs thousands: 5420 -> 0 with everything else typed (standalone judge and the
app). decomp-repair rule `thumb_far_literal_address_as_record_member`.

**It only pays off last.** On the untouched draft (3820) the same edit is worse, 4460. That draft held each address in a
pointer local and reached a 4-byte record as `q = base + (*p << 2); q[2] = v;`. Typing one address at a time scored
4755 to 5010, all worse than the draft, and the last edit went from 4770 to 0. A greedy search can't cross that, so type
every address at once from the matched neighbours' externs: that C was exact at its first compile.

Failed: the record's bytes as `extern u8 D[][4]` with `D[i][2]` (8775). The column is added to the symbol first (`adds r1,
r4, #2`), where the target keeps it in the store (`strb r1, [r0, #2]`): it needs named members.
Under old_agbcc the exact C scores 75.

One function.
