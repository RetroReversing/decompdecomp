---
title: old_agbcc: one arm's lookup and store as static inline helpers keep its offset constant out of the other arm's
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 369-instruction GBA sequence player. A loop
has two arms that both look an element up through a bank of offsets with the same constant 0x410. The target holds it in
a high register for the first arm (`add r0, r12`) but makes it again in the second (`ldr r3, =0x414` ... `subs r3, #4`).
The second arm then tests the element for an end marker (two 0xFFFF halfwords) and stores it, or clears the slot.

The source change, and the measured result before and after (scores, the judge used): written out in both arms, the best
form scored 3582 and spilled hoisted values. With the second arm's lookup as `static inline u16 *get_note(Player *, s32
id)` and the test with both stores as `static inline void set_note(Player *, s32 i, s32 id)` around it, 180. The last 180
was `pat = cur->ptr; cur->ptr = pat + 1; ... pat[1].id`, written as `cur->ptr++; pat = cur->ptr; ... pat->id`: 0, and the
app recorded the match. Standalone judge throughout.

Failed experiments that would otherwise be repeated: the lookup helper alone is worse (5642), and so is a helper for the
first arm's lookup (6542, 6622 with both). The lookup helper with only the end-marker test inlined reached 1735. The bank
as a record, another operand order and no bank local made no difference (3632 each).

What is controlled evidence and what is one function: one function, each step judged whole. In the loop dump the inlined
lookup adds the constant straight to a register, so it is not a movable of its own; why the second helper also frees the
other registers was not isolated.
