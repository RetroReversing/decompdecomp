---
title: a frame pair whose second member is read back after the next record store was stored half through a pointer, half as a member
kind: finding
compiler: SN GCC 2.7.2 build 0006 (sn-n64-272-0006), -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the case looked like: a menu drawer of an N64 puzzle game, 278 instructions. The target copies a loaded pointer
(`lw $v0, 0x7c($s1); move $v1, $v0; lw $v0, 0x40($v0); lw $v1, 0x40($v1)`), stores two halfwords in the frame, uses the first
from its register, and after `sh $v0, 8($v1)` reads the second back (`lhu $v0, 0x12($sp)`).

The source change, and the measured result (the app's judge, recorded as matched):

    static inline void getX(Obj *o, s16 *x) { *x = o->cur->img->x; }
    ...  getX(o, &p.x); p.y = o->cur->img->y;      /* p is a record of two s16 in the frame */

in place of two locals copied into `p`: 1110 -> 5. Both members through out-pointers (frame-pair-out-pointers-second-pointer-load-copy.md)
is 540, or 525 with y first: the copy is there, the `lhu` is not.

Why: the plain store (`*x`) lets sched lift the second pointer load, as in that entry. The member store `p.y = ..` is a record
store, and cse forgets a record's value at the next store to another record, so `p.y` is loaded again; a value stored through a plain
pointer at a fixed frame address is kept. So the member the target reads back tells which of the two was written as a member. (The
reads that follow are from scores and rows, not from pass dumps of this function.)

The last 5 was `addu $v0, $s1, $v0` for `addu $v0, $v0, $s1` at `o->labels[o->sel]`: an array of pointers read as one-member
records (`struct { void *v; } labels[6]`, `o->labels[o->sel].v`) -> 0.

Failed: `s16 *v` with `v[0]`, `v[1]` keeps the frame address in a register. Library (decomp-repair #6248):
`frame_pair_plain_store_then_record_store` 1110 -> 5, then `member_pointer_array_of_element_records` -> 0.
