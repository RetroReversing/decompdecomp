---
title: two frame halfwords stored after both reads, then a barrier: an out-parameter getter in a do-while(0) macro
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

The same drawer starts with `base.x = o->anim->x4->k[o->frame].x` and the same for `y`. The target forms the element's address
twice (so cse did not join them), loads both halfwords, stores both, and only then goes on (`lhu; lhu; sh; sh; lw`).

Three things together give that order. The first store stands between the reads, so cse forgets the addresses. It goes through a
plain `s16 *`, not a record member, so it does not conflict with the record reads and the first scheduler moves it down.
The loop notes of a `do { } while (0)` stop it there.

The source change, and the measured result before and after (scores, the judge used):

`do { getOffset(o, &base.x, &base.y); } while (0);`, or the two pointers in the scope itself: 1040 -> 745, the block exact. Rule:
`frame_pair_full_reads_through_member_pointers_scope` (decomp-repair #6231).

Failed experiments that would otherwise be repeated:

Plain member stores 1040; an inline setter given both values 1150 (cse joins the addresses); the out-parameter getter without the
scope 1770 (the stores sink past the next statements); two separate `s16` locals 1779.

What is controlled evidence and what is one function:

One function; `frame-pair` cases with one pointer load are in decomp-repair's `frame_pair_stores_through_member_pointers`.
