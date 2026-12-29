---
title: A register copy and an early -4 mask are three rounded-up sizes (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 244-instruction GBA sound-driver function
(old_agbcc, `-mthumb-interwork -O2`) that works out four buffer sizes, stores them in a record and returns their total.
Its end reads `adds r4, r7, #0; str r4; movs r2, #4; rsbs r2, r2, #0; str r3; adds r1, r5, #3; ands r1, r2; str r1`: a
copy nobody needs, and a mask built two stores before its only use.

The source change, and the measured result before and after (scores, the judge used): the source rounds up all three
sizes, `p->b = (b + 3) & ~3; p->c = (c + 3) & ~3; p->d = (d + 3) & ~3;`. The first two are only ever set from
constants and shifts that leave the low bits clear, so the compiler drops their masks; what stays is the copy and the
shared `-4`. Alone it took the saved best from 695 to 210. Then, in this order, each an improvement (standalone
judge): each code size written as a difference of two symbols in its arm, `n += end - start;`, instead of two
literals chosen in the arms and subtracted once (150); plain tests of the flags byte, `if (!(p->flags & 8))`, instead of
a mask local and a copy of the byte (110); the total returned from the members just stored (0). A fresh typed rewrite
was exact as well, and the app records it matched. decomp-repair rules `thumb_stored_sizes_all_rounded_up`,
`thumb_code_span_differences_in_arms`, `thumb_staged_mask_tests_reread_byte`, `thumb_total_of_stored_members_reread`.

In the typed rewrite two more things decided registers r8 and r9 and the operand order of the sum: the total built with
`+=` one term at a time (one expression left 15), and the local of the last term declared before the one summed ahead of
it (20 -> 0). The project's agbcc loads the flags byte before the mask (`ldrb; movs; ands`, 120) where the target and
old_agbcc build the mask first (`movs; ldrb; ands`).

Failed experiments that would otherwise be repeated: declaration order of the size locals, swapped load order of the
address pairs and other mask spellings on the old draft (40 tries by earlier agents, none below 685).

What is controlled evidence and what is one function: the scores are controlled; one function. That the compiler drops
the masks because it knows the low bits is read from its output, not from a dump.
