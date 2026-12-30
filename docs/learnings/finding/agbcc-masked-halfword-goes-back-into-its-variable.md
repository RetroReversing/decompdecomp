---
title: A masked register value narrowed before the call's first argument is assigned back to its halfword local
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-30
---

What it looked like: 56 instructions, `agbcc -mthumb-interwork -O2`. A `u16` getter's result is masked with one of two
constants and handed to a setter:

    lsls r0, #16; lsrs r1, r0, #16; cmp r4, #0; beq; ldr r0, =0xFFFFBFFF; b 1f; ldr r0, =0xFFFFDFFF
    1: ands r0, r1; lsls r0, #16; lsrs r1, r0, #16; movs r0, #0x80; lsls r0, #19; bl set

The `lsls/lsrs` pair comes before the first argument is built, and the `and` is in the constant's register. The mask is a
word local of its own and the narrowed value goes back into the `u16` local:

    u16 cnt = get(REG);
    s32 next;
    if (flag != 0) { next = cnt & ~0x4000; } else { next = cnt & ~0x2000; }
    cnt = next;
    set(REG, cnt);

1805 (saved best) -> 0 in the app. What the other spellings give (standalone judge): `cnt &= ~0x4000;` on the `u16` 1285
(the narrowing is dropped), on an `s32` local 15 (`ands r1, r0` in place), `set(REG, next)` without the assignment
705 to 955 (narrowed after the first argument, or not at all).

One function, about 150 spellings judged; the pass that decides it was not read.
