---
title: IDO -O2 set-up of a small linked ring is three for loops on one counter over a pointer table, the last one unrolled
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 782-instruction N64 set-up routine (also `-woff 649,838,712`): some twenty sprites claimed and configured, then five
0x50-byte records inside the object, a table of pointers to them, and next and previous links that close the ring. The
target loops with `slti $at, $a1, 0x190` over three stepped cursors, then with `slti $at, $a2, 4`, then has four `lw; lw; sw`
groups with no loop, and before them `addiu $a2, $zero, 5` with `sll $t5, $a2, 2; addu $t6, $s0, $t5; lw 0x208($t6)` for the
last link. m2c drafts the last read as `M2C_FIELD((arg0 + (5 * 4)), s32 *, 0x208)`. The saved best after 68 attempts was
795: goto loops, fences, a frame 0x18 too large, and the constant folded into the offset (`lw 0x21c($s0)`).

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then the app: 0.

```c
for (i = 0; i < 5; i++) {
    o->p[i] = &o->e[i];
    o->p[i]->x = 0.0f;
    o->p[i]->y = 0.0f;
    identity(o->p[i]->m);
}
for (i = 0; i < 4; i++) { o->p[i]->next = o->p[i + 1]; }
o->p[i]->next = o->p[0];
for (i = 1; i < 5; i++) { o->p[i]->prev = o->p[i - 1]; }   /* unrolled whole */
o->p[0]->prev = o->p[i - 1];                               /* the 5 kept in $a2 */
```

| edit | score |
|---|---|
| saved best | 795 |
| the three loops, through a local `o = (Obj *) arg0` | 34 |
| the three loops, on the parameter itself | 20 |
| and the object's `cur = p[0]` store before the `0x11DF` store it followed | 0 |

The same loops as pointer arithmetic (`((f32 **) ((s8 *) arg0 + 0x20C))[i]`) are exact too, so no record type is needed.

decomp-repair: rule `m2c_linked_ring_table_loops` (#5563) writes the loops from the saved best (795 -> 20) and from m2c's
drafts (5980 -> 818, 6196 -> 83); `late_load_store_hoist` (older) does the last step (20 -> 0).

Failed experiments that would otherwise be repeated:

- A second counter for the last two loops: the first loop then ends on `addiu $at, $zero, 0x190; bne`, its spill slots move
  by 4 and the later counter is `$v1`, not `$a2`.
- A local copy of the parameter for the record pointer: two of the first loop's three spill slots move and its two first
  moves change places (34 against 20).

What is controlled evidence and what is one function:

One function, exact bytes. The two failed experiments differ from the exact source in that one thing. The count is five here;
other counts unroll differently and were not tried.
