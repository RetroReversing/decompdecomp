---
title: a pointer copied right after its load (`lw $v0; move $v1, $v0`), a halfword read through each copy into a frame pair, is an inline getter with out-parameters
kind: finding
compiler: SN GCC 2.7.2 build 0006 (sn-n64-272-0006), -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-25
---

What the case looked like: two functions of an N64 puzzle game, 53 and 173 instructions, each with one residue. The target
loads a child pointer once, copies it, and reads one halfword through each register before it stores the pair in the
frame: `lw $v0, 0x48($s0); move $v1, $v0; lhu $a0, 0x28($v0); lhu $v0, 0x2a($v1); sh $v0, 0x12($sp)`. Ours had no
`move` and read both halfwords through `$v0`.

The source change, and the measured result (the app's judge, both recorded as matched):

    static inline void getPos(Obj *o, s32 i, s16 *x, s16 *y) { *x = o->list[i]->pos.x; *y = o->list[i]->pos.y; }
    ...  getPos(obj, i, &p.x, &p.y);

in place of `x = o->list[i]->pos.x; s = o->list[i]; y = s->pos.y; p.x = x; p.y = y;`: 115 -> 0, and the same edit 130 -> 0
in the other function (`o->child->x`, no subscript).

Why, from the pass dumps of the first function:
- `.rtl` and `.cse`: the pointer is loaded twice, with the store of the first halfword between the loads. That store
  makes cse forget the first load, so both stay.
- `.sched`: the store goes through a plain `s16 *`, so its MEM has no in-struct mark (`mem:HI`, not `mem/s:HI`). At a fixed
  frame address it does not conflict with a load from a record, and the second load moves above it, next to the first.
- `.greg`: reload_cse turns the second load into `$v1 = $v0`.
A direct `p.x = ...;` is a record store (`mem/s`). The scheduler keeps it before the second load, so there are two `lw`.
So a pointer copy beside its load can mean two reads with a store between them. No spelling with one read gives it.

Failed experiments that would otherwise be repeated (first function, 115 at the start): direct member stores `p.x = ..; p.y = ..;`
710, y first 410; an `s16 p[2]` written directly 710; value getters 721; a setter `set(&p, x, y)` 1276; a getter returning the
record 1528; a getter given a `Pos *` (`p->x = ...`, a record store again) 1567; a getter given the child pointer once
(`get(o->list[i], &p.x, &p.y)`) 115, unchanged. Exact too: two getters of one value each, scalars `x`, `y` for the
record, and `s16 *a = &p.x; s16 *b = &p.y; *a = ..; *b = ..;` with no inline function. `*&p.x = ..` was exact in the first
function and 345 in the second. In the second, `o->state = -1` written before the getter's call scored 135.

What is controlled evidence and what is one function: two functions, both exact. The dumps are of the first only.
Library: decomp-repair rules `stack_pair_narrow_members_inline_out_getter` (writes the getter) and
`frame_pair_stores_through_member_pointers` (#6222: from a pointer held in a local, or a subscripted one), whose child is
exact on both from the C before the fix. See also second-field-read-reload-cse.md, the same pass on a value.
